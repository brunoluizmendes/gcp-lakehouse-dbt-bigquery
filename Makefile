UV ?= uv
PYTHON_VERSION ?= 3.11
APP ?= gcp-lakehouse-dbt-bigquery
TERRAFORM_DIR ?= infra/terraform
LOCAL_TELEMETRY_ENV = GCP_LAKEHOUSE_TELEMETRY_BACKEND=mock

.PHONY: setup fmt lint test demo dbt check doctor clean terraform-init terraform-fmt terraform-validate

setup:
	$(UV) sync --python $(PYTHON_VERSION) --extra dev

fmt:
	$(UV) run ruff format src tests
	terraform -chdir=$(TERRAFORM_DIR) fmt -recursive

lint:
	$(UV) run ruff check src tests

test:
	$(UV) run pytest

demo:
	$(LOCAL_TELEMETRY_ENV) $(UV) run $(APP) demo

dbt:
	$(LOCAL_TELEMETRY_ENV) $(UV) run $(APP) ingest
	$(LOCAL_TELEMETRY_ENV) $(UV) run $(APP) validate
	$(LOCAL_TELEMETRY_ENV) $(UV) run $(APP) transform

doctor:
	$(LOCAL_TELEMETRY_ENV) $(UV) run $(APP) doctor

terraform-init:
	terraform -chdir=$(TERRAFORM_DIR) init -backend=false

terraform-fmt:
	terraform -chdir=$(TERRAFORM_DIR) fmt -check -recursive

terraform-validate: terraform-init
	terraform -chdir=$(TERRAFORM_DIR) validate

check: doctor lint test demo terraform-fmt terraform-validate

clean:
	rm -rf artifacts .pytest_cache .ruff_cache
	rm -rf dbt/runtime_seeds dbt/logs dbt/target
	rm -rf $(TERRAFORM_DIR)/.terraform
