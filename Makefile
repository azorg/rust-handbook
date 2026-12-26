# Сборка справочника из Markdown в ODT и PDF.
#
#   make            # собрать ODT и PDF (по умолчанию)
#   make odt        # только ODT (со стилями и обновлённым оглавлением)
#   make pdf        # только PDF (HTML + CSS -> WeasyPrint)
#   make check      # проверить наличие инструментов сборки
#   make clean      # удалить артефакты сборки и временные файлы
#
# Вся логика — в tools/build.sh; Makefile лишь orchestрирует и следит
# за пересборкой по времени изменения исходников.

SHELL := /bin/bash
ROOT  := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))
TOOLS := $(ROOT)tools

MD   := $(ROOT)Rust-справочник.md
ODT  := $(ROOT)Rust-справочник.odt
PDF  := $(ROOT)Rust-справочник.pdf

# Все исходники, от которых зависит результат.
SOURCES := $(MD) \
           $(TOOLS)/build.sh \
           $(TOOLS)/style.css \
           $(TOOLS)/template.html \
           $(TOOLS)/make_ref_odt.py \
           $(TOOLS)/post_odt.py \
           $(TOOLS)/uno_update.py

.PHONY: all odt pdf check clean help

all: $(ODT) $(PDF)

# Пересборка одного файла: build.sh всегда пишет оба, поэтому
# зависимости у odt и pdf одинаковые (весь пайплайн).
$(ODT) $(PDF): $(SOURCES)
	@bash $(TOOLS)/build.sh

odt: $(ODT)

pdf: $(PDF)

check:
	@missing=0; \
	for t in pandoc weasyprint soffice python3; do \
	  if command -v $$t >/dev/null 2>&1; then \
	    echo "  [ok] $$t"; \
	  else \
	    echo "  [НЕТ] $$t"; missing=1; \
	  fi; \
	done; \
	python3 -c "import uno" 2>/dev/null \
	  && echo "  [ok] python uno" \
	  || { echo "  [НЕТ] python uno (LibreOffice UNO)"; missing=1; }; \
	exit $$missing

clean:
	rm -f $(ODT) $(PDF)
	rm -f $(TOOLS)/reference.odt $(TOOLS)/rust-ref.odt
	rm -rf $(TOOLS)/__pycache__
	@echo "Артефакты сборки удалены (исходники не тронуты)."

help:
	@sed -n '2,10p' $(ROOT)Makefile | sed 's/^# \{0,1\}//'