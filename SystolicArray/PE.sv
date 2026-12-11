module PE #(parameter WIDTH = 8, ACC = 24)
(
    input logic clk,
    input logic en,
    input logic rst,
    input logic [WIDTH-1:0] fmap_in,
    input logic [WIDTH-1:0] w_in,
    input logic [ACC-1:0] psum_in,
    output logic [ACC-1:0] fmap_out,
    output logic [ACC-1:0] psum_out
);

logic [WIDTH-1:0] stationary;

always_ff @(posedge clk) begin
    if (rst) begin
        stationary <= 0;
        fmap_out <= 0;
        psum_out <= 0;
    end else begin
        if (en) begin
            stationary <= w_in;
        end

        fmap_out <= fmap_in;
        psum_out <= psum_in + fmap_in * stationary;
    end
end

endmodule
