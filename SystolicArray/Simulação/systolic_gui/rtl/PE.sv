// PE de referência: en carrega o peso, start habilita os registradores de passagem. Tudo com sinal.
module PE #(parameter WIDTH = 8, parameter ACC = 24) (
    input  logic clk, rst, en, start,
    input  logic signed [WIDTH-1:0] fmap_in, w_in,
    input  logic signed [ACC-1:0]   psum_in,
    output logic signed [WIDTH-1:0] fmap_out,
    output logic signed [ACC-1:0]   psum_out
);
    logic signed [WIDTH-1:0] stationary;

    always_ff @(posedge clk or negedge rst) begin
        if (!rst) begin
            stationary <= 0;
            fmap_out   <= 0;
            psum_out   <= 0;
        end else begin
            if (en) stationary <= w_in;
            if (start) begin
                fmap_out <= fmap_in;
                psum_out <= psum_in + fmap_in * stationary;
            end
        end
    end
endmodule
