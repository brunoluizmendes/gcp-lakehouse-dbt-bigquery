PYTHON ?= python3

        install:
	$(PYTHON) -m pip install --upgrade pip
	$(PYTHON) -m pip install -e '.[dev]'

        lint:
	$(PYTHON) -m ruff check src tests

        test:
	$(PYTHON) -m pytest

        demo:
	$(PYTHON) -m gcp_lakehouse_demo demo

        dbt-run:
	cd dbt && dbt seed --profiles-dir . && dbt run --profiles-dir . && dbt test --profiles-dir .

        terraform-fmt:
	terraform -chdir=infra/terraform fmt -check -recursive
