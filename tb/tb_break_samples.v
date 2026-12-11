`timescale 1ns/1ps
`include "uart_params.vh"
// 断流标记样本台：
// 同一段波形同时喂给两套顶层，一套按「计入标记」口径、一套按「不计入」口径，
// 逐样本打印两边的断流标记与收字成列是否成功，页面直接拿这份读数对拍。
// 短帧由本台内的一只发送器按接收节拍吐出，保证常规短低电平对照稳定；
// 长拉低样本用旁路把线按住，制造“长时间持续拉低”。
module tb_break_samples;
    reg clk, rst_n;
    reg tx_start;
    reg [7:0] tx_data;

    reg  drive_low;      // 1 = 旁路把线按住拉低（长拉低样本）
    wire tx_line;
    wire line = drive_low ? 1'b0 : tx_line;

    wire cnt_seen, ign_seen;
    wire cnt_done, ign_done;
    wire cnt_ferr, ign_ferr;
    wire [7:0] cnt_data, ign_data;

    wire tick;
    baud_gen #(.DIV(`SF_BAUD_DIV)) u_baud (
        .clk(clk), .rst_n(rst_n), .enable(1'b1), .tick(tick)
    );

    uart_tx u_tx (
        .clk(clk), .rst_n(rst_n), .tick(tick), .start(tx_start), .data(tx_data),
        .parity_bit(1'b0), .use_parity(1'b0),
        .busy(), .line_out(tx_line), .done()
    );

    uart_top DUT_CNT (
        .clk(clk), .rst_n(rst_n), .tx_start(1'b0), .tx_data(8'h00),
        .use_parity(1'b0), .odd_mode(1'b0), .loopback(1'b0),
        .ext_line_in(line), .break_count_en(1'b1),
        .line_out(), .tx_busy(), .tx_done(),
        .rx_data(cnt_data), .rx_busy(), .rx_done(cnt_done),
        .frame_err(cnt_ferr), .parity_err(), .break_seen(cnt_seen),
        .sticky()
    );

    uart_top DUT_IGN (
        .clk(clk), .rst_n(rst_n), .tx_start(1'b0), .tx_data(8'h00),
        .use_parity(1'b0), .odd_mode(1'b0), .loopback(1'b0),
        .ext_line_in(line), .break_count_en(1'b0),
        .line_out(), .tx_busy(), .tx_done(),
        .rx_data(ign_data), .rx_busy(), .rx_done(ign_done),
        .frame_err(ign_ferr), .parity_err(), .break_seen(ign_seen),
        .sticky()
    );

    integer cnt_succ, ign_succ;
    integer cnt_base, ign_base;   // 长拉低开始前已收成的短帧数
    integer fails;
    initial fails = 0;

    initial clk = 0;
    always #1 clk = ~clk;

    always @(posedge clk) begin
        if (cnt_done && !cnt_ferr) cnt_succ <= cnt_succ + 1;
        if (ign_done && !ign_ferr) ign_succ <= ign_succ + 1;
    end

    task scen_begin;
        begin
            rst_n = 0; drive_low = 0; tx_start = 0; tx_data = 8'h00;
            cnt_succ = 0; ign_succ = 0;
            repeat (4) @(negedge clk);
            rst_n = 1;
            repeat (2) @(posedge clk);
        end
    endtask

    // snap：打印样本读数，并核对两种口径结果必须成对相反。
    // 长拉低样本：计入口径必须记一记断流，且不得把长低电平当数据帧收成功；
    //             不计入口径必须无断流记录。
    // 对照样本：两边都不得点亮标记。
    task snap;
        input [8*16-1:0] name;
        input             is_long;
        begin
            @(negedge clk);
            $display("BRK_SNAP %0s cnt_seen=%0d ign_seen=%0d cnt_delta=%0d ign_delta=%0d cnt_succ=%0d ign_succ=%0d",
                     name, cnt_seen, ign_seen, cnt_succ - cnt_base, ign_succ - ign_base,
                     cnt_succ, ign_succ);
            if (is_long) begin
                if (cnt_seen !== 1'b1 || ign_seen !== 1'b0) begin
                    $display("BRK_FAIL %0s policy_mismatch cnt=%0d ign=%0d", name, cnt_seen, ign_seen);
                    fails = fails + 1;
                end
                if (cnt_succ !== cnt_base) begin
                    $display("BRK_FAIL %0s count_policy_took_low_as_frame base=%0d now=%0d",
                             name, cnt_base, cnt_succ);
                    fails = fails + 1;
                end
            end else begin
                if (cnt_seen !== 1'b0 || ign_seen !== 1'b0) begin
                    $display("BRK_FAIL %0s control_marked cnt=%0d ign=%0d", name, cnt_seen, ign_seen);
                    fails = fails + 1;
                end
            end
        end
    endtask

    // 旁路把线按住拉低 n 拍，再放开；记录长拉低开始前的短帧基线
    task hold_low;
        input integer n;
        begin
            cnt_base = cnt_succ; ign_base = ign_succ;
            @(negedge clk); drive_low = 1;
            repeat (n) @(posedge clk);
            @(negedge clk); drive_low = 0;
            repeat (6) @(posedge clk);
        end
    endtask

    // 一只常规短帧：起位 + 8 数据位 + 止位，由发送器负责时序
    task send_frame;
        input [7:0] d;
        begin
            @(negedge clk);
            tx_data  = d;
            tx_start = 1'b1;
            @(negedge clk);
            tx_start = 1'b0;
            wait (u_tx.busy === 1'b0 && tx_start === 1'b0);
            repeat (8) @(posedge clk);
        end
    endtask

    localparam integer LONGER = `SF_BREAK_HOLD * 3;
    localparam integer CRIT   = `SF_BREAK_HOLD;
    localparam integer MIDLEN = `SF_BREAK_HOLD + 10;
    localparam integer SHORT  = 4;
    localparam integer BELOW  = `SF_BREAK_HOLD - 4;   // 差一点够长，仍算普通低电平

    initial begin
        // 更长拉低：空闲线上超长拉低
        scen_begin;
        hold_low(LONGER);
        snap("longer", 1'b1);

        // 恰好卡在临界长度
        scen_begin;
        hold_low(CRIT);
        snap("critical", 1'b1);

        // 长拉低落在帧间空闲期：正常短帧先落地，再在空闲期来长拉低
        scen_begin;
        send_frame(8'hA5);
        snap("idle_frame_ok", 1'b0);
        hold_low(LONGER);
        snap("idle_gap", 1'b1);

        // 长拉低落在帧传输中途：短帧进行到一半被按住
        scen_begin;
        @(negedge clk);
        tx_data = 8'h3C; tx_start = 1;
        @(negedge clk); tx_start = 0;
        repeat (10) @(posedge clk);
        cnt_base = cnt_succ; ign_base = ign_succ;
        @(negedge clk); drive_low = 1;
        repeat (MIDLEN) @(posedge clk);
        @(negedge clk); drive_low = 0;
        repeat (8) @(posedge clk);
        snap("midframe", 1'b1);

        // 常规短低电平对照：完整短帧，标记应保持为空
        scen_begin;
        send_frame(8'h5A);
        snap("control_short", 1'b0);

        // 短低电平对照：短暂毛刺，标记应保持为空
        scen_begin;
        hold_low(SHORT);
        snap("control_glitch", 1'b0);

        // 差一点够长的低电平：两种口径下都应保持为空
        scen_begin;
        hold_low(BELOW);
        snap("control_below", 1'b0);

        if (fails == 0) $display("TB_PASS break_samples");
        else begin $display("TB_FAIL break_samples fails=%0d", fails); $finish; end
        $finish;
    end

    initial begin
        #2000000;
        $display("TB_TIMEOUT");
        $finish;
    end
endmodule
