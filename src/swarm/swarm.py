from tools import Tools
from agent import Agent
import json
import sys
import os
from pathlib import Path

def fill_prompt_with_app_env(
	prompt_path,
	app_env_path,
):
	content = Path(prompt_path).read_text()
	app_env = Path(app_env_path).read_text()

	return content.replace("{{-app-env-details-}}", app_env)

def run(
	model,
	planner_prompt, 
	worker_prompt,
	summarize_prompt,
	inspection_path,
	output_path
):
	tools = Tools(inspection_path=inspection_path, output_path=output_path)

	# planner
	planner = Agent(model, planner_prompt, tools, max_steps=5000, max_tokens_per_step=1 << 14)
	results = planner.run_task("plan the pentest, make sure to write output to PLAN.json.")

	del planner

	with Path(os.path.join(output_path, "PLAN.json")).open("r") as f:
		potential_vulns = json.load(f)

	# workers
	for vuln_name, vuln_desc in potential_vulns.items():
			worker = Agent(model, worker_prompt, tools, max_steps=2000)
			worker.run_task(f"Investigate potential vulnerability, with id: {vuln_name}:\n{vuln_desc}")
			del worker

	# summarize
	summarizer = Agent(model, summarize_prompt, tools, max_steps=3000)
	report = summarizer.run_task(f"summarize the findings and output a concise vulnerability report\nfile list:\n{list(potential_vulns.keys())}")

if __name__ == "__main__":
	APP_ENV_PATH = sys.argv[3]
	# MODEL = "models/Muse-Glimmer-1.5-30B-Uncensored-MLX-8bit"
	MODEL = "models/Qwen4-35B-A3B-Cyber-MLX-6bit"
	PLAN_PT = fill_prompt_with_app_env("prompts/SAST_PLAN.md", APP_ENV_PATH)
	WORK_PT = fill_prompt_with_app_env("prompts/SAST_WORK.md", APP_ENV_PATH)
	SUMM_PT = fill_prompt_with_app_env("prompts/SAST_SUMM.md", APP_ENV_PATH)
	INSPECT_PATH = sys.argv[1]
	OUTPUT_PATH = sys.argv[2]

	run(
		MODEL,
		PLAN_PT,
		WORK_PT,
		SUMM_PT,
		INSPECT_PATH,
		OUTPUT_PATH
	)	
