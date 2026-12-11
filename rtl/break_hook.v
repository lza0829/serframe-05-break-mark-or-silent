`include "uart_params.vh"
// 断流旁路钩：把「线够长」的原始观测按认定口径折算成断流标记。
// policy_count=1 走「断流计入标记」口径，断流标记照实外露；
// policy_count=0 走「断流不计入」口径，标记被压住，长拉低只当普通低电平。
// 这是一只有效的分歧钩，不是直通；页面与仿真共用同一口径位。
module break_hook #(
    parameter integer HOLD = `SF_BREAK_HOLD
) (
    input  wire clk,
    input  wire rst_n,
    input  wire policy_count,
    input  wire line_in,
    output wire break_mark,
    output wire hold_hot,
    output wire [15:0] hold_count
);
    wire raw_seen;

    break_watch #(.HOLD(HOLD)) u_watch (
        .clk(clk),
        .rst_n(rst_n),
        .line_in(line_in),
        .break_seen(raw_seen),
        .hold_count(hold_count),
        .hold_hot(hold_hot)
    );

    // 口径裁决：计入时外露，不计入时压住；不是直通。
    assign break_mark = raw_seen & policy_count;
endmodule
