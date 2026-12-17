module PE #(parameter WIDTH = 8, ACC = 24)
(
    input logic clk,
    input logic en,
    input start,
    input logic rst,
    input logic signed [WIDTH-1:0] fmap_in,
    input logic signed [WIDTH-1:0] w_in,
    input logic signed [ACC-1:0] psum_in,
    output logic signed [WIDTH-1:0] fmap_out,
    output logic signed [ACC-1:0] psum_out
);

logic [WIDTH-1:0] stationary;

always_ff @(posedge clk or negedge rst) begin
    if (!rst) begin
        stationary <= 0;
        fmap_out <= 0;
        psum_out <= 0;
    end else begin
        if (en) begin
            stationary <= w_in;
        end
        if (start) begin
            fmap_out <= fmap_in;
            psum_out <= psum_in + fmap_in * stationary;
        end
    end
end

endmodule
