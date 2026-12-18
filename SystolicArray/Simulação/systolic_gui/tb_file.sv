// Testbench dirigido por arquivo: lê W e X de entrada.txt, escreve Y em saida.txt.
// Formato de entrada: SIZE*SIZE inteiros de W (linha a linha), depois SIZE*SIZE de X.
// Formato de saída: 1a linha "OK <bordas>" ou "TIMEOUT"; depois Y[c][s], uma linha por c.
module tb_file #(parameter WIDTH = 8, parameter SIZE = 3, parameter ACC = 20) ();

    logic clk = 0, rst = 0, en = 0, valid_out;
    logic signed [WIDTH-1:0] W [0:SIZE-1][0:SIZE-1];
    logic signed [WIDTH-1:0] X [0:SIZE-1][0:SIZE-1];
    logic signed [ACC-1:0]   Y [0:SIZE-1][0:SIZE-1];

    string in_path  = "entrada.txt";
    string out_path = "saida.txt";
    integer fi, fo, n = -1;
    int tmp;

    SystolicArray #(.WIDTH(WIDTH), .SIZE(SIZE), .ACC(ACC)) dut (
        .clk(clk), .rst(rst), .en(en), .W(W), .X(X), .Y(Y), .valid_out(valid_out)
    );

    always #1 clk = ~clk;

    // n = índice da borda de clock (0 = borda que amostra en pela primeira vez)
    always @(posedge clk) if (en) n <= n + 1;

    task automatic write_y(input string status);
        fo = $fopen(out_path, "w");
        $fdisplay(fo, "%s", status);
        if (status != "TIMEOUT")
            for (int c = 0; c < SIZE; c++) begin
                for (int s = 0; s < SIZE; s++) $fwrite(fo, "%0d ", Y[c][s]);
                $fwrite(fo, "\n");
            end
        $fclose(fo);
    endtask

    initial begin
        #5000;
        write_y("TIMEOUT");
        $finish;
    end

    initial begin
        void'($value$plusargs("in=%s", in_path));
        void'($value$plusargs("out=%s", out_path));

        fi = $fopen(in_path, "r");
        if (fi == 0) begin
            $display("ERRO: nao abriu %s", in_path);
            $finish;
        end
        for (int r = 0; r < SIZE; r++)
            for (int c = 0; c < SIZE; c++) begin
                void'($fscanf(fi, "%d", tmp)); W[r][c] = tmp;
            end
        for (int r = 0; r < SIZE; r++)
            for (int c = 0; c < SIZE; c++) begin
                void'($fscanf(fi, "%d", tmp)); X[r][c] = tmp;
            end
        $fclose(fi);

        #4 rst = 1;
        repeat (2) @(posedge clk);
        @(negedge clk) en = 1;

        wait (valid_out);
        @(negedge clk);
        write_y($sformatf("OK %0d", n));
        $finish;
    end
endmodule
