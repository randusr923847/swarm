from tools import Tools
from log import Log
from agent import Agent
import json
import sys
import os
from pathlib import Path
import tomllib

def fill_prompt_with_app_env(
	prompt_path,
	app_env_path,
):
	content = Path(prompt_path).read_text()
	app_env = Path(app_env_path).read_text()

	return content.replace("{{-app-env-details-}}", app_env)

def run(
	plan_model,
	work_model,
	summ_model,
	planner_prompt, 
	worker_prompt,
	summarize_prompt,
	inspection_path,
	output_path,
	log_file_path
):
	tools = Tools(inspection_path=inspection_path, output_path=output_path)
	logger = Log(log_file_path)
	plan_path = Path(os.path.join(output_path, "PLAN.json"))

	# planner
	if not plan_path.exists():
		print("starting planning phase ...")
		logger.out("starting planning phase ...")
		planner = Agent(plan_model, planner_prompt, tools, logger, max_steps=5000, max_tokens_per_step=1 << 14, debug_print=True)
		results = planner.run_task("plan the pentest, make sure to write output to PLAN.json.")

		del planner

	with Path(os.path.join(output_path, "PLAN.json")).open("r") as f:
		potential_vulns = json.load(f)

	# workers
	print("starting workers phase ...")
	logger.out("starting workers phase ...")
	for vuln_name, vuln_desc in potential_vulns.items():
			if not Path(os.path.join(output_path, f"{vuln_name}.md")).exists():
				print(f"starting worker for {vuln_name} ...")
				logger.out(f"starting worker for {vuln_name} ...")
				worker = Agent(work_model, worker_prompt, tools, logger, max_steps=2000, debug_print=True)
				worker.run_task(f"Investigate potential vulnerability, with id: {vuln_name}:\n{vuln_desc}")
				del worker

	# summarize
	print("starting summarizer")
	logger.out("starting summarizer")
	summarizer = Agent(summ_model, summarize_prompt, tools, logger, max_steps=3000, debug_print=True)
	report = summarizer.run_task(f"summarize the findings and output a concise vulnerability report\nfile list:\n{list(potential_vulns.keys())}")

if __name__ == "__main__":
	if len(sys.argv) < 2:
		print("pass config toml file param")
		sys.exit(1)

	CONFIG_PATH = sys.argv[1]
	
	with open(CONFIG_PATH, "rb") as f:
		config = tomllib.load(f)

	APP_ENV_PATH = config["app-env-path"]
	PLAN_MODEL = config["plan-model"]
	WORK_MODEL = config["work-model"] or PLAN_MODEL
	SUMM_MODEL = config["summ-model"] or PLAN_MODEL
	PLAN_PT = fill_prompt_with_app_env("prompts/SAST_PLAN.md", APP_ENV_PATH)
	WORK_PT = fill_prompt_with_app_env("prompts/SAST_WORK.md", APP_ENV_PATH)
	SUMM_PT = fill_prompt_with_app_env("prompts/SAST_SUMM.md", APP_ENV_PATH)
	INSPECT_PATH = config["inspect-path"]
	OUTPUT_PATH = config["output-path"]
	LOG_PATH = config["log-path"]

	run(
		PLAN_MODEL,
		WORK_MODEL,
		SUMM_MODEL,
		PLAN_PT,
		WORK_PT,
		SUMM_PT,
		INSPECT_PATH,
		OUTPUT_PATH,
		LOG_PATH
	)	
