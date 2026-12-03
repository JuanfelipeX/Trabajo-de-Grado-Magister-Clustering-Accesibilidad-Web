# Motor: XeLaTeX (requerido por fontspec)
$pdf_mode = 5;
# Si el editor (p. ej. VS Code / LaTeX Workshop) llama a latexmk con -pdf,
# esa opcion fuerza pdflatex. Estas lineas hacen que aun asi se use XeLaTeX.
$pdflatex = 'xelatex %O %S';
$xelatex  = 'xelatex %O %S';
# Bibliografia con biber (biblatex-apa)
$bibtex_use = 2;
$biber = 'biber %O %S';
