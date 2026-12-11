`include "uart_params.vh"
// 断流守望：线连续拉低达到 HOLD 拍即视为「够长的低电平」。
// break_seen 在此低电平段内点亮并保持到复位，作为一记断流记录；
// hold_hot 在本次拉低段内一旦够长就保持，供接收侧据口径决定是否拒绝成帧。
// 拉低拍数的统计与口径无关，两种口径看到的是同一段波形。
module break_watch #(
    parameter integer HOLD = `SF_BREAK_HOLD
) (
    input  wire clk,
    input  wire rst_n,
    input  wire line_in,
    output reg  break_seen,
    output reg [15:0] hold_count,
    output reg  hold_hot
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            hold_count <= 16'd0;
            hold_hot   <= 1'b0;
            break_seen <= 1'b0;
        end else if (line_in) begin
            hold_count <= 16'd0;
            hold_hot   <= 1'b0;
        end else begin
            if (hold_count < 16'd65535) hold_count <= hold_count + 1'b1;
            if ((hold_count + 16'd1) >= HOLD) begin
                hold_hot   <= 1'b1;
                break_seen <= 1'b1;
            end
        end
    end
endmodule
