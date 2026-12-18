# SystolicArray

Um multiplicador de matrizes em hardware, escrito em SystemVerilog. É um array sistólico de PEs com o dataflow **weight stationary**: cada PE guarda o seu peso e só os dados andam pela grade.

O tamanho da matriz e a largura dos dados são parametrizáveis. Mude o `SIZE` e a grade de PEs, os atrasos de entrada e os de saída se reconstroem sozinhos.

Você carrega os pesos, entrega as colunas de X e recebe `Y = Wᵀ · X`, com um sinal avisando quando o resultado está pronto.

## O que tem de legal

- **Parametrizável de verdade.** `SIZE`, `WIDTH` e `ACC` controlam a grade, o barramento e o acumulador, tudo gerado com `generate`.
- **Weight stationary.** Cada peso fica parado na sua PE e é reaproveitado a cada coluna de X que passa. Menos movimento de dados, que é o ponto desse tipo de arquitetura.
- **Alimentação em cascata.** Buffers de atraso entregam cada linha de X no ciclo certo, e a saída é realinhada antes de chegar em `Y`.
- **Latência previsível.** O resultado fica pronto em `3·SIZE − 1` ciclos de clock, e o `valid_out` avisa na hora.

## Como funciona

Cada PE é um MAC com um registrador de peso. As ativações andam para a direita, as somas parciais descem pelas colunas e cada coluna da grade entrega uma saída. Como os dados chegam em diagonal, a entrada atrasa cada linha em um ciclo a mais que a anterior, e a saída desfaz essa defasagem.

## Arquivos

- `PE.sv`: o elemento de processamento.
- `SystolicArray.sv`: a grade de PEs, os buffers de atraso e o controle.
- `SystolicArray_tb.sv`: testbench que roda uma multiplicação e compara com o resultado esperado.