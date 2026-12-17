module SystolicArray_tb #(
    parameter WIDTH = 8,
    parameter SIZE  = 3,
    parameter ACC   = 20
) ();

    logic clk_tb, rst_tb, en_tb, valid_out;
    logic signed [WIDTH-1:0] W_tb [0:SIZE-1][0:SIZE-1];
    logic signed [WIDTH-1:0] X_tb [0:SIZE-1][0:SIZE-1];
    logic signed [ACC-1:0]   Y_tb [0:SIZE-1][0:SIZE-1];

    // Cópias em int, só para calcular o esperado e imprimir
    int Wi    [SIZE][SIZE];
    int Xi    [SIZE][SIZE];
    int Y_exp [SIZE][SIZE];
    int Y_obt [SIZE][SIZE];
    int erros = 0;

    SystolicArray #(.WIDTH(WIDTH), .SIZE(SIZE), .ACC(ACC)) dut (
        .clk(clk_tb), .rst(rst_tb), .en(en_tb),
        .W(W_tb), .X(X_tb), .Y(Y_tb), .valid_out(valid_out)
    );

    initial begin
        clk_tb = 0;
        forever #1 clk_tb = ~clk_tb;
    end

    // Imprime a linha i de uma matriz: |  a  b  c |
    task automatic print_row(input int M [SIZE][SIZE], input int i);
        $write("| ");
        for (int j = 0; j < SIZE; j++) $write("%3d ", M[i][j]);
        $write("|");
    endtask

    // Timeout
    initial begin
        #2000;
        $display("TIMEOUT: valid_out nunca subiu");
        $finish;
    end

    initial begin
        $dumpfile("dump.vcd");
        $dumpvars(0, SystolicArray_tb);

        rst_tb = 0;
        en_tb  = 0;

        W_tb = '{ '{1, 2, 3},
                  '{2, 3, 1},
                  '{3, 3, 2} };
        X_tb = '{ '{1, 0, 0},
                  '{0, 1, 0},
                  '{0, 0, 1} };

        // Cópias em int e esperado: Y[c][s] = soma_r W[r][c] * X[r][s]  (Y = Wt . X)
        for (int r = 0; r < SIZE; r++)
            for (int c = 0; c < SIZE; c++) begin
                Wi[r][c] = W_tb[r][c];
                Xi[r][c] = X_tb[r][c];
            end

        for (int c = 0; c < SIZE; c++)
            for (int s = 0; s < SIZE; s++) begin
                Y_exp[c][s] = 0;
                for (int r = 0; r < SIZE; r++)
                    Y_exp[c][s] += Wi[r][c] * Xi[r][s];
            end

        #4 rst_tb = 1;
        repeat (2) @(posedge clk_tb);
        en_tb = 1;

        wait (valid_out);
        @(negedge clk_tb);   // folga para Y já estar estável

        for (int c = 0; c < SIZE; c++)
            for (int s = 0; s < SIZE; s++)
                Y_obt[c][s] = Y_tb[c][s];

        $display("");
        $display("Y = Wt . X   (Y[c][s] = soma_r W[r][c] * X[r][s])");
        $display("");
        $display("%-17s%-17s%-17s%s", "W", "X", "Y esperado", "Y obtido");
        for (int i = 0; i < SIZE; i++) begin
            print_row(Wi, i);    $write("  ");
            print_row(Xi, i);    $write("  ");
            print_row(Y_exp, i); $write("  ");
            print_row(Y_obt, i); $write("\n");
        end
        $display("");

        for (int c = 0; c < SIZE; c++)
            for (int s = 0; s < SIZE; s++)
                if (Y_obt[c][s] !== Y_exp[c][s]) begin
                    erros++;
                    $display("ERRO em Y[%0d][%0d]: obtido %0d, esperado %0d",
                             c, s, Y_obt[c][s], Y_exp[c][s]);
                end

        if (erros == 0) $display("PASSOU");
        else            $display("FALHOU: %0d erros", erros);

        $finish;
    end

endmodule
