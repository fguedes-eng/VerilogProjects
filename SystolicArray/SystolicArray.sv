module SystolicArray #(
    WIDTH = 8,
    SIZE = 3,
    ACC = 20,

    localparam COUNT = $clog2(SIZE + 1)
) (
    input logic clk,
    input logic rst,
    input logic en,
    input logic [WIDTH-1:0] W [SIZE-1:0][0:SIZE-1],
    input logic [WIDTH-1:0] X [SIZE-1:0][0:SIZE-1],
    output logic [ACC-1:0] Y [SIZE-1:0][SIZE-1:0]
);

wire signed [WIDTH-1:0] x_wire [0:SIZE-1][0:SIZE]; //linha e coluna (tem uma coluna a mais)
wire signed [ACC-1:0] psum_wire [0:SIZE][0:SIZE-1]; //linha e coluna (tem uma linha a mais)
logic [COUNT-1:0] count;


genvar row, col;

generate
    for (col = 0; col < SIZE; col = col + 1) begin :gen_cols
        assign psum_wire[0][col] = 0;

        for (row = 0; row < SIZE; row = row + 1) begin :gen_rows
            PE #(
                .WIDTH(WIDTH),
                .ACC(ACC)
            ) pe (
                .clk(clk),
                .rst(rst),
                .en(en),
                .fmap_in(x_wire[row][col]),
                .w_in(W[row][col]),
                .psum_in(psum_wire[row][col]),

                .fmap_out(x_wire[row][col + 1]),
                .psum_out(psum_wire[row + 1][col])
            );
        end
    end
endgenerate

/*
 Bloco com intenção de gerar atrasos na alimentação das PEs
 para cada linha da matriz de entrada, para gerar os zeros
 cascateados exigidos para a conta da array
*/
logic [WIDTH-1:0] reg_in_conn [SIZE-1:0]; //fios de cada linha entre os primeiros regs e as linhas de entrada

for (genvar row_in = 1; row_in < SIZE; row_in++) begin :gen_row_in
    logic [WIDTH-1:0] regs_delay [row_in-1:0];

    for (genvar reg_pos = 0; reg_pos < row_in; reg_pos++) begin :gen_regs //cria e encadeia row regs

        if (reg_pos == 0) begin
            always_ff @(posedge clk or negedge rst) begin
                if (!rst)
                    regs_delay[0] <= 0;
                else
                    regs_delay[0] <= reg_in_conn[row_in]; //o primeiro reg é conectado no fio de entrada
            end
        end else begin
            always_ff @(posedge clk or negedge rst) begin
                if (!rst)
                    regs_delay[reg_pos] <= 0;
                else
                    regs_delay[reg_pos] <= regs_delay[reg_pos - 1]; //os próximos regs são encadeados um ao outro
            end
        end
    end

    assign x_wire[row_in][0] = regs_delay[row_in - 1]; //associa o wire de entrada com o reg de saída para cada linha
end
assign x_wire[0][0] = reg_in_conn[0];

/*
 Fim do bloco
*/


/*
 Esse bloco coloca sequencialmente cada coluna de entrada nas linhas correspondentes
*/
always_ff @(posedge clk or negedge rst) begin
    if (!rst) begin
        count <= 0;
    end else begin
        if (en) begin
            if (count < SIZE) begin
                count <= count + 1'b1;
            end
        end
    end
end

int row_comb;
always_comb begin : blockName

    if (!rst) begin
        for (row_comb = 0; row_comb < SIZE; row_comb++)
            reg_in_conn[row_comb] = 0;
    end else begin
        if (en) begin
            if (count < SIZE) begin
                for (row_comb = 0; row_comb < SIZE; row_comb++)
                    reg_in_conn[row_comb] = X[row_comb][count];
            end else begin
                for (row_comb = 0; row_comb < SIZE; row_comb++)
                    reg_in_conn[row_comb] = 0;
            end
        end else begin
            for (row_comb = 0; row_comb < SIZE; row_comb++)
            reg_in_conn[row_comb] = 0;
        end
    end
end

endmodule
