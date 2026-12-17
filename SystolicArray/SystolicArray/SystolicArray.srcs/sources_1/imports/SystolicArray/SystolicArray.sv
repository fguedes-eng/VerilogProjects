module SystolicArray #(
    parameter WIDTH = 8,
    parameter SIZE = 3,
    parameter ACC = 20,

    localparam COUNT = $clog2(SIZE + 1),
    localparam COUNT_OUT = $clog2(SIZE * 2 + 1)
) (
    input logic clk,
    input logic rst,
    input logic en,
    input logic signed [WIDTH-1:0] W [0:SIZE-1][0:SIZE-1],
    input logic signed [WIDTH-1:0] X [0:SIZE-1][0:SIZE-1],
    output logic signed [ACC-1:0] Y [0:SIZE-1][0:SIZE-1],
    output logic valid_out
);

wire signed [WIDTH-1:0] x_wire [0:SIZE-1][0:SIZE]; //fio de entrada e saída das fmaps das PEs - linha e coluna (tem uma coluna a mais)
wire signed [ACC-1:0] psum_wire [0:SIZE][0:SIZE-1]; //fio entrada e saída de soma das PEs - linha e coluna (tem uma linha a mais)
logic [COUNT-1:0] count;
logic [COUNT_OUT-1:0] count_out;
logic [COUNT-1:0] count_out_y;
logic start;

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
                .start(start),
                .fmap_in(x_wire[row][col]),
                .w_in(W[row][col]),
                .psum_in(psum_wire[row][col]),

                .fmap_out(x_wire[row][col + 1]),
                .psum_out(psum_wire[row + 1][col])
            );
        end
    end
endgenerate

always_ff @(posedge clk or negedge rst) begin
    if (!rst)
        start <= 1'b0;
    else
        start <= en;
end

/***********************************************************\
 BLOCO DE GERAÇÃO DE REGS DE ATRASO ENTRE X E A ARRAY DE PES
\***********************************************************/
logic [WIDTH-1:0] reg_in_conn [SIZE-1:0]; //conexão entre os primeiros regs e as linhas de saída de X

for (genvar row_in = 1; row_in < SIZE; row_in++) begin :gen_row_in
    logic [WIDTH-1:0] regs_in_delay [row_in-1:0];

    for (genvar reg_pos_in = 0; reg_pos_in < row_in; reg_pos_in++) begin :gen_regs_in //cria e encadeia row regs

        if (reg_pos_in == 0) begin :gen_first_reg_in
            always_ff @(posedge clk or negedge rst) begin
                if (!rst) begin
                    regs_in_delay[0] <= 0;
                end else begin
                    if (start)
                        regs_in_delay[0] <= reg_in_conn[row_in]; //o primeiro reg de cada linha é conectado no fio de entrada
                end
            end
        end else begin :gen_regs_chain_in
            always_ff @(posedge clk or negedge rst) begin
                if (!rst) begin
                    regs_in_delay[reg_pos_in] <= 0;
                end else begin
                    if (start)
                        regs_in_delay[reg_pos_in] <= regs_in_delay[reg_pos_in - 1]; //os próximos regs são encadeados um ao outro
                end
            end
        end
    end

    assign x_wire[row_in][0] = regs_in_delay[row_in - 1]; //associa o wire de entrada das PEs com o último reg para cada linha
end

assign x_wire[0][0] = reg_in_conn[0];

/*********\
 FIM BLOCO
\*********/


/**********************************************************\
 BLOCO DE CONTADOR PARA CONTROLE DE SELEÇÃO DAS LINHAS DE X
\**********************************************************/
always_ff @(posedge clk or negedge rst) begin
    if (!rst) begin
        count <= 0;
    end else begin
        if (start) begin // para de contar se não estiver habilitado
            if (count < SIZE - 1) begin //para de contar depois de SIZE - 1
                count <= count + 1'b1;
            end
        end
    end
end
/*********\
 FIM BLOCO
\*********/

/*************************************\
 BLOCO DE CONEXÃO DE X COM COM OS REGS
\*************************************/
int row_comb;
always_comb begin : gen_in_conn

    for (row_comb = 0; row_comb < SIZE; row_comb++)
        reg_in_conn[row_comb] = X[row_comb][count];
end
/*********\
 FIM BLOCO
\*********/

/*************************************************************************\
 BLOCO DE GERAÇÃO DE REGS DE ATRASO ENTRE A SAÍDA DAS PES E A ENTRADA DE Y
\*************************************************************************/

logic [ACC-1:0] reg_out_conn [SIZE-1:0]; //conexão entre o último reg de cada coluna e a entrada de Y

for (genvar col_out = SIZE; col_out > 1; col_out--) begin :gen_col_out //aqui col começa no máximo e vai pro mínimo, pois o número de regs começa no máximo e vai pra 0 conforme a coluna avança
    logic [ACC-1:0] regs_out_delay [col_out-1:0];

    for (genvar reg_pos_out = 0; reg_pos_out < col_out; reg_pos_out++) begin :gen_regs_out
        if (reg_pos_out == 0) begin :gen_first_reg_out

            always_ff @(posedge clk or negedge rst) begin
                if (!rst) begin
                    regs_out_delay[0] <= 1'b0;
                end else begin
                    if (start)
                        regs_out_delay[0] <= psum_wire[SIZE][SIZE - col_out]; //o primeiro reg de cada coluna é conectado diretamente à saída da última psum de cada coluna das PEs
                end
            end
        end else begin :gen_regs_chain_out

            always_ff @(posedge clk or negedge rst) begin
                if (!rst) begin
                    regs_out_delay[reg_pos_out] <= 1'b0;
                end else begin
                    if (start)
                        regs_out_delay[reg_pos_out] <= regs_out_delay[reg_pos_out - 1];
                end
            end
        end
    end

    assign reg_out_conn[SIZE - col_out] = regs_out_delay[(col_out - 1) - 1]; //saída do último reg que carrega count para o demux
end

assign reg_out_conn[SIZE - 1] = psum_wire[SIZE][SIZE - 1];
/*********\
 FIM BLOCO
\*********/

/******************************************************************\
 BLOCO DE CONTADOR PARA SELEÇÃO DE Y PARA RECEBER AS SAÍDAS DAS PES
\******************************************************************/
always_ff @(posedge clk or negedge rst) begin
    if (!rst) begin
        count_out <= 0;
        count_out_y <= 0;
    end else begin
        if (start) begin // para de contar se não estiver habilitado
            if (count_out < SIZE * 2 - 1) begin //para de contar depois de SIZE * 2 (para passar por todas as PEs e chegar em Y)
                count_out <= count_out + 1'b1;
            end else begin
                if (count_out_y < SIZE - 1)
                    count_out_y <= count_out_y + 1'b1;
            end
        end
    end
end
/*********\
 FIM BLOCO
\*********/

/******************************************\
 BLOCO DE CONEXÃO DE Y COM A SAÍDA DOS REGS
\******************************************/
int col_comb;
always_ff @(posedge clk) begin
    for (col_comb = 0; col_comb < SIZE; col_comb++)
        Y[col_comb][count_out_y] <= reg_out_conn[col_comb];
end
/*********\
 FIM BLOCO
\*********/

always_ff @(posedge clk or negedge rst) begin
    if (!rst) begin
        valid_out <= 1'b0;
    end else begin
        valid_out <= (count_out_y == SIZE - 1) ? 1'b1 : 0;
    end
end

endmodule
