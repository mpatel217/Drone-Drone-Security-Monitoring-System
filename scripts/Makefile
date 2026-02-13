# Drone Security Agent - Development Automation

# Variables
PYTHON = python
PIP = pip
VENV = venv
SRC_DIR = src
TEST_DIR = tests
DOCS_DIR = docs

# Colors for output
RED = \033[0;31m
GREEN = \033[0;32m
YELLOW = \033[1;33m
BLUE = \033[0;34m
NC = \033[0m # No Color

.PHONY: help install install-dev setup clean test test-unit test-integration test-performance test-coverage lint format docs run simulate docker-build docker-run

help: ## Show this help message
	@echo "$(BLUE)Drone Security Agent - Development Commands$(NC)"
	@echo ""
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "$(GREEN)%-20s$(NC) %s\n", $$1, $$2}' $(MAKEFILE_LIST)

install: ## Install dependencies
	@echo "$(YELLOW)Installing dependencies...$(NC)"
	$(PIP) install -r requirements.txt

install-dev: ## Install development dependencies
	@echo "$(YELLOW)Installing development dependencies...$(NC)"
	$(PIP) install -r requirements.txt
	$(PIP) install -e ".[dev]"

setup: ## Complete project setup
	@echo "$(YELLOW)Setting up project...$(NC)"
	@if [ ! -d "$(VENV)" ]; then \
		echo "Creating virtual environment..."; \
		$(PYTHON) -m venv $(VENV); \
	fi
	@echo "Activating virtual environment and installing dependencies..."
	@. $(VENV)/bin/activate && $(PIP) install --upgrade pip && $(PIP) install -r requirements.txt
	@echo "Creating directories..."
	@mkdir -p data/databases data/models logs reports
	@echo "Copying environment file..."
	@if [ ! -f ".env" ]; then cp .env.example .env; fi
	@echo "Initializing database..."
	@. $(VENV)/bin/activate && $(PYTHON) scripts/init_database.py
	@echo "$(GREEN)Setup complete! Activate the virtual environment with: source venv/bin/activate$(NC)"

clean: ## Clean temporary files and caches
	@echo "$(YELLOW)Cleaning temporary files...$(NC)"
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	find . -type f -name ".coverage" -delete
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	find . -type d -name ".mypy_cache" -exec rm -rf {} +
	rm -rf build/ dist/ htmlcov/

test: ## Run all tests
	@echo "$(YELLOW)Running all tests...$(NC)"
	$(PYTHON) -m pytest $(TEST_DIR) -v

test-unit: ## Run unit tests only
	@echo "$(YELLOW)Running unit tests...$(NC)"
	$(PYTHON) -m pytest $(TEST_DIR)/unit -v

test-integration: ## Run integration tests only
	@echo "$(YELLOW)Running integration tests...$(NC)"
	$(PYTHON) -m pytest $(TEST_DIR)/integration -v

test-performance: ## Run performance tests
	@echo "$(YELLOW)Running performance tests...$(NC)"
	$(PYTHON) -m pytest $(TEST_DIR)/performance -v --benchmark-only

test-coverage: ## Run tests with coverage report
	@echo "$(YELLOW)Running tests with coverage...$(NC)"
	$(PYTHON) -m pytest $(TEST_DIR) --cov=$(SRC_DIR) --cov-report=html --cov-report=term-missing
	@echo "$(GREEN)Coverage report generated in htmlcov/index.html$(NC)"

test-watch: ## Run tests in watch mode
	@echo "$(YELLOW)Running tests in watch mode...$(NC)"
	$(PYTHON) -m pytest-watch $(TEST_DIR)

lint: ## Run code linting
	@echo "$(YELLOW)Running code linting...$(NC)"
	$(PYTHON) -m flake8 $(SRC_DIR) $(TEST_DIR)
	$(PYTHON) -m mypy $(SRC_DIR)

format: ## Format code
	@echo "$(YELLOW)Formatting code...$(NC)"
	$(PYTHON) -m black $(SRC_DIR) $(TEST_DIR)
	$(PYTHON) -m isort $(SRC_DIR) $(TEST_DIR)

format-check: ## Check code formatting
	@echo "$(YELLOW)Checking code formatting...$(NC)"
	$(PYTHON) -m black --check $(SRC_DIR) $(TEST_DIR)
	$(PYTHON) -m isort --check-only $(SRC_DIR) $(TEST_DIR)

docs: ## Generate documentation
	@echo "$(YELLOW)Generating documentation...$(NC)"
	@if [ -d "$(DOCS_DIR)/_build" ]; then rm -rf $(DOCS_DIR)/_build; fi
	sphinx-build -b html $(DOCS_DIR) $(DOCS_DIR)/_build
	@echo "$(GREEN)Documentation generated in docs/_build/index.html$(NC)"

docs-serve: ## Serve documentation locally
	@echo "$(YELLOW)Serving documentation on http://localhost:8080$(NC)"
	cd $(DOCS_DIR)/_build && $(PYTHON) -m http.server 8080

run: ## Run the application
	@echo "$(YELLOW)Starting Drone Security Agent...$(NC)"
	$(PYTHON) -m $(SRC_DIR).main

simulate: ## Run simulation mode
	@echo "$(YELLOW)Running simulation...$(NC)"
	$(PYTHON) scripts/run_simulation.py

benchmark: ## Run performance benchmarks
	@echo "$(YELLOW)Running performance benchmarks...$(NC)"
	$(PYTHON) scripts/benchmark.py

init-db: ## Initialize database
	@echo "$(YELLOW)Initializing database...$(NC)"
	$(PYTHON) scripts/init_database.py

download-models: ## Download AI models
	@echo "$(YELLOW)Downloading AI models...$(NC)"
	$(PYTHON) scripts/download_models.py

# Docker commands
docker-build: ## Build Docker image
	@echo "$(YELLOW)Building Docker image...$(NC)"
	docker build -t drone-security-agent .

docker-run: ## Run Docker container
	@echo "$(YELLOW)Running Docker container...$(NC)"
	docker run -p 8000:8000 -v $(PWD)/data:/app/data drone-security-agent

docker-dev: ## Run development Docker compose
	@echo "$(YELLOW)Starting development environment...$(NC)"
	docker-compose -f docker-compose.dev.yml up --build

docker-stop: ## Stop Docker containers
	@echo "$(YELLOW)Stopping Docker containers...$(NC)"
	docker-compose -f docker-compose.dev.yml down

# Quality assurance
qa: format lint test ## Run all quality assurance checks
	@echo "$(GREEN)All quality checks passed!$(NC)"

ci: format-check lint test-coverage ## Run CI pipeline locally
	@echo "$(GREEN)CI pipeline completed!$(NC)"

# Development helpers
dev-setup: setup install-dev ## Complete development setup
	@echo "$(GREEN)Development environment ready!$(NC)"

dev-reset: clean setup ## Reset development environment
	@echo "$(GREEN)Development environment reset!$(NC)"

check-env: ## Check environment setup
	@echo "$(YELLOW)Checking environment...$(NC)"
	@echo "Python version: $$($(PYTHON) --version)"
	@echo "Pip version: $$($(PIP) --version)"
	@if [ -f ".env" ]; then echo "Environment file: ✓"; else echo "Environment file: ✗ (copy .env.example to .env)"; fi
	@if [ -d "$(VENV)" ]; then echo "Virtual environment: ✓"; else echo "Virtual environment: ✗ (run make setup)"; fi
	@if [ -f "data/databases/drone.db" ]; then echo "Database: ✓"; else echo "Database: ✗ (run make init-db)"; fi

# Production deployment
prod-build: ## Build production Docker image
	@echo "$(YELLOW)Building production Docker image...$(NC)"
	docker build -f docker/Dockerfile.prod -t drone-security-agent:prod .

prod-deploy: ## Deploy to production
	@echo "$(YELLOW)Deploying to production...$(NC)"
	docker-compose -f docker-compose.prod.yml up -d

# Monitoring and maintenance
logs: ## View application logs
	@echo "$(YELLOW)Viewing logs...$(NC)"
	tail -f logs/drone_agent.log

logs-errors: ## View error logs only
	@echo "$(YELLOW)Viewing error logs...$(NC)"
	grep -i error logs/drone_agent.log | tail -20

monitor: ## Start monitoring dashboard
	@echo "$(YELLOW)Starting monitoring dashboard...$(NC)"
	docker-compose -f docker-compose.monitoring.yml up -d

backup: ## Backup data
	@echo "$(YELLOW)Creating backup...$(NC)"
	@mkdir -p backups
	@tar -czf backups/backup_$$(date +%Y%m%d_%H%M%S).tar.gz data/ logs/
	@echo "$(GREEN)Backup created in backups/$(NC)"

# Help with common issues
troubleshoot: ## Show troubleshooting information
	@echo "$(BLUE)Troubleshooting Guide$(NC)"
	@echo ""
	@echo "$(YELLOW)Common Issues:$(NC)"
	@echo "1. Module not found errors: run 'make install'"
	@echo "2. Database errors: run 'make init-db'"
	@echo "3. Test failures: run 'make test-unit' first, then 'make test-integration'"
	@echo "4. Performance issues: check 'logs/drone_agent.log' for memory usage"
	@echo "5. Model loading errors: run 'make download-models'"
	@echo ""
	@echo "$(YELLOW)Environment Check:$(NC)"
	@$(MAKE) check-env

version: ## Show version information
	@echo "$(BLUE)Drone Security Agent$(NC)"
	@echo "Version: 1.0.0-prototype"
	@echo "Python: $$($(PYTHON) --version)"
	@echo "Environment: $$(if [ -f '.env' ]; then echo 'Development'; else echo 'Not configured'; fi)"