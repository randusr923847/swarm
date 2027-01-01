import subprocess
import os
import resource
import signal
import selectors
import time
from pathlib import Path
import requests

class Tools:
	READ_ONLY_SBPL = '''
		(version 1)
		(deny default)

		;; --- run processes at all ---
		(allow process-exec)
		(allow process-fork)

		;; --- system info that libc/libSystem query at startup ---
		(allow sysctl-read)

		;; --- stat / lstat / readlink / access(2) anywhere ---
		(allow file-read-metadata)

		;; --- the actual grant: readable contents under one tree ---
		(allow file-read-data (subpath (param "INSPECTION_PATH")))

		;; --- dynamic loader + runtime data ---
		(allow file-read-data
    		(subpath "/usr/lib")
    		(subpath "/System/Library")
    		(subpath "/usr/share")
    		(literal "/dev/null")
    		(literal "/dev/urandom")
				(literal "/bin/sh")
				(literal "/"))

		;; --- shell piping ---
		(allow file-write-data
				(literal "/dev/null")
				(literal "/dev/stdout")
				(literal "/dev/stderr")
				(literal "/dev/tty")
				(subpath "/dev/fd"))
	'''

	def __init__(
		self, 
		inspection_path = None, 
		output_path = None,
		exec_timeout = 300,
		exec_max_cpu = 10,
		exec_max_out = 10 << 20,
		exec_max_mem = 512 << 20,
		exec_max_nproc = 64
	):
		if inspection_path:
			self.inspection_path = os.path.realpath(inspection_path)
		else:
			self.inspection_path = None
		
		if output_path:
			self.output_path = os.path.realpath(output_path)
		else:
			self.output_path = None

		self.exec_timeout = exec_timeout
		self.exec_max_cpu = exec_max_cpu
		self.exec_max_out = exec_max_out
		self.exec_max_mem = exec_max_mem
		self.exec_max_nproc = exec_max_nproc

	# for testing only
	def multiply(self, a: float, b: float) -> str:
		"""
		A function that multiplies two numbers

		Args:
			a: The first number to multiply
			b: The second number to multiply
		"""
		return str(float(a) * float(b))

	def get_file(self, file_name: str) -> Path:
		if not self.output_path:
			raise RuntimeError("This tool was not given permission to run. Do not use it.")

		cleaned_file_name = Path(file_name).name
		file_path = Path(os.path.join(self.output_path, cleaned_file_name))
		return file_path

	def read_output_file(self, file_name: str) -> str:
		"""
		A function that reads a file from the output directory and returns its contents.
		
		Args:
			file_name: The name of the file you are reading
		"""
		return self.get_file(file_name).read_text()

	def write_output_file(self, file_name: str, content: str) -> str:
		"""
		A function that creates a new file in the output directory and writes the given content to it.
		Returns the number of bytes written.

		If this tool fails because the file already exists decide whether to use a different file name or edit the file instead.

		Args:
			file_name: The name of the file you are creating
			content: The content to be placed in the new file
		"""
		with self.get_file(file_name).open("x") as f:
			ret = f.write(content)

		return str(ret)

	def append_to_output_file(self, file_name: str, addition: str) -> str:
		"""
		A function that appends to a file in the output directory.
		Returns the number of bytes written.

		Args:
			file_name: The name of the file you are appending to
			addition: The content to add to the end of the file
		"""
		with self.get_file(file_name).open("a") as f:
			ret = f.write(content)

		return str(ret)

	def edit_output_file(self, file_name: str, old_text: str, new_text: str) -> str:
		"""
		A function that replaces an old text with new text in a file in the output directory.
		Returns True if successful.

		Args:
			file_name: The name of the file you are editing
			old_text: The exact text you are replacing. Must exist only once in the contents of the file
			new_text: The exact text that will replace the old text in the file
		"""
		file_path = self.get_file(file_name)

		old_content = file_path.read_text()
		new_content = old_content.replace(old_text, new_text)

		temp = file_path.with_name(file_path.name + ".tmp")

		with temp.open("x") as f:
			f.write(new_content)

		temp.replace(file_path)

		return str(not temp.exists())

	def get_request(self, url: str) -> str:
		"""
		A function for making HTTP get requests and getting their text response.

		Examples of usage values for url:
			https://duckduckgo.com/?q=host%20header%20injection%20vulnerability%20in%20koa
			https://www.endorlabs.com/learn/cve-2026-27959-koa

		Args:
			url: The url you want to request content from.
					 Always use https. DuckDuckGo is prefered to Google for searches.
		"""
		if not url.startswith("https://"):
			raise ValueError("invalid url; must use https")

		if "google.com" in url:
			raise ValueError("invalid url; don't use Google")

		resp = requests.get(url, timeout=self.exec_timeout)

		content = resp.text

		if len(content) > self.exec_max_out:
			raise RuntimeError("content of url too large")

		return content

	def exec(self, script: str) -> str:
		"""
		A function that executes a shell script with read-only permissions for the inspection directory.
		No network or file write permissions are given.
		Returns the stdout and sterr.

		Args:
			script: The shell script string to execute

		Examples of values for script:
			ls src
			cat models.py
			cat views.py | grep crypto
		"""
		if not self.inspection_path:
			raise RuntimeError("This tool was not given permission to run. Do not use it.")

		if "\x00" in script:
			raise ValueError("script contains NUL")

		if len(script) > 1 << 16:
			raise ValueError("script too long")

		def limits():
			resource.setrlimit(resource.RLIMIT_CPU, (self.exec_max_cpu, self.exec_max_cpu + 1))
			# resource.setrlimit(resource.RLIMIT_AS, (self.exec_max_mem, self.exec_max_mem))
			# resource.setrlimit(resource.RLIMIT_NPROC, (self.exec_max_nproc, self.exec_max_nproc))
			resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))

		p = subprocess.Popen(
			["/usr/bin/sandbox-exec",
			 "-D", f"INSPECTION_PATH={self.inspection_path}", 
			 "-p", self.READ_ONLY_SBPL, 
			 "/bin/sh", "-c", script],
			env={"PATH": "/usr/bin:/bin"},
			cwd=self.inspection_path,
			stdin=subprocess.DEVNULL,	
			stdout=subprocess.PIPE,
			stderr=subprocess.STDOUT,
			bufsize=0,
			start_new_session=True,
			preexec_fn=limits,
		)

		def kill():
			try:
				os.killpg(p.pid, signal.SIGKILL)
			except (ProcessLookupError, PermissionError):
				pass

		sel = selectors.DefaultSelector()
		sel.register(p.stdout, selectors.EVENT_READ)
		
		chunks, total, truncated = [], 0, False
		deadline = time.monotonic() + self.exec_timeout

		try:
			while True:
				remaining = deadline - time.monotonic()

				if remaining <= 0:
					kill()
					p.wait()
					raise TimeoutError(f"timed out after {self.exec_timeout}")

				if not sel.select(remaining):
					continue

				b = p.stdout.read(1 << 16)

				if not b:
					break

				total += len(b)
				if total > self.exec_max_out:
					truncated = True
					break

				chunks.append(b)
		finally:
			kill()
			p.wait()
			sel.close()
			p.stdout.close()

		if truncated:
			kill()
			p.wait()

			chunks.append(b"\n --- output truncated ---")

		try:
			p.wait(timeout=max(0.1, deadline - time.monotonic()))
		except subprocess.TimeoutExpired:
			kill()
			p.wait()
			raise TimeoutError(f"timed out after {self.exec_timeout}")

		return b"".join(chunks).decode("utf-8", "replace")

	def as_dict(self) -> dict:
		return {
			"exec": self.exec,
			"write_output_file": self.write_output_file,
			"append_to_output_file": self.append_to_output_file,
			"read_output_file": self.read_output_file,
			"edit_output_file": self.edit_output_file,
			"get_request": self.get_request,
			# "multiply": self.multiply
		}


if __name__ == "__main__":
	import sys
	tools = Tools(inspection_path=sys.argv[1])
	print(tools.exec("pwd && ls -l"))
