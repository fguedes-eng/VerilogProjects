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

wire signed [WIDTH-1:0] x_wire [0:SIZE-1][0:SIZE];
wire signed [ACC-1:0] psum_wire [0:SIZE][0:SIZE-1];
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

logic [WIDTH-1:0] reg_in_conn [SIZE-1:0];

for (genvar row_in = 1; row_in < SIZE; row_in++) begin :gen_row_in
    logic [WIDTH-1:0] regs_in_delay [row_in-1:0];

    for (genvar reg_pos_in = 0; reg_pos_in < row_in; reg_pos_in++) begin :gen_regs_in

        if (reg_pos_in == 0) begin
            always_ff @(posedge clk or negedge rst) begin
                if (!rst) begin
                    regs_in_delay[0] <= 0;
                end else begin
                    if (start)
                        regs_in_delay[0] <= reg_in_conn[row_in];
                end
            end
        end else begin
            always_ff @(posedge clk or negedge rst) begin
                if (!rst) begin
                    regs_in_delay[reg_pos_in] <= 0;
                end else begin
                    if (start)
                        regs_in_delay[reg_pos_in] <= regs_in_delay[reg_pos_in - 1];
                end
            end
        end
    end

    assign x_wire[row_in][0] = regs_in_delay[row_in - 1];
end

assign x_wire[0][0] = reg_in_conn[0];

always_ff @(posedge clk or negedge rst) begin
    if (!rst) begin
        count <= 0;
    end else begin
        if (start) begin
            if (count < SIZE - 1) begin
                count <= count + 1'b1;
            end
        end
    end
end

int row_comb;
always_comb begin : blockName

    for (row_comb = 0; row_comb < SIZE; row_comb++)
        reg_in_conn[row_comb] = X[row_comb][count];
end

logic [ACC-1:0] reg_out_conn [SIZE-1:0];

for (genvar col_out = SIZE; col_out > 1; col_out--) begin :gen_col_out
    logic [ACC-1:0] regs_out_delay [col_out-1:0];

    for (genvar reg_pos_out = 0; reg_pos_out < col_out; reg_pos_out++) begin :gen_regs_out
        if (reg_pos_out == 0) begin

            always_ff @(posedge clk or negedge rst) begin
                if (!rst) begin
                    regs_out_delay[0] <= 1'b0;
                end else begin
                    if (start)
                        regs_out_delay[0] <= psum_wire[SIZE][SIZE - col_out];
                end
            end
        end else begin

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

    assign reg_out_conn[SIZE - col_out] = regs_out_delay[(col_out - 1) - 1];
end

assign reg_out_conn[SIZE - 1] = psum_wire[SIZE][SIZE - 1];

always_ff @(posedge clk or negedge rst) begin
    if (!rst) begin
        count_out <= 0;
        count_out_y <= 0;
    end else begin
        if (start) begin
            if (count_out < SIZE * 2 - 1) begin
                count_out <= count_out + 1'b1;
            end else begin
                if (count_out_y < SIZE - 1)
                    count_out_y <= count_out_y + 1'b1;
            end
        end
    end
end

int col_comb;
always_ff @(posedge clk) begin
    for (col_comb = 0; col_comb < SIZE; col_comb++)
        Y[col_comb][count_out_y] <= reg_out_conn[col_comb];
end

always_ff @(posedge clk) begin
    if (!rst) begin
        valid_out <= 1'b0;
    end else begin
        valid_out <= (count_out_y == SIZE - 1) ? 1'b1 : 0;
    end
end

endmodule
