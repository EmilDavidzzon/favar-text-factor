# Build the report PDF. Needs a TeX distribution with latexmk.
.PHONY: all clean words

all: report.pdf

report.pdf: main.tex sections/*.tex references.bib $(wildcard generated/*)
	latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex
	cp main.pdf report.pdf

words:
	texcount -inc -sum -total main.tex

clean:
	latexmk -C main.tex
