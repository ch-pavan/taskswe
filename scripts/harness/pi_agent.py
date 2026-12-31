"""Harbor's Pi agent, with Pi's current package and a model on a server of our own.
Harbor 0.20.0 still installs the old package name. Everything else is Pi's default: its prompt, its tools, its history handling."""
import json
import os
import platform
import shlex
from pathlib import Path

from harbor.agents.installed.node_install import nvm_node_install_snippet
from harbor.agents.installed.pi import Pi

VERSION = "1.12.0"
PLACE = "/opt/pi"  # Pi, Node and their settings stay out of the home folder, where a task may keep its files
ENV = {"PI_CODING_AGENT_DIR": f"{PLACE}/agent", "NODE_COMPILE_CACHE": f"{PLACE}/cache"}


class PiLocal(Pi):
    """Reads MODEL_URL, MODEL_CONTEXT, MODEL_MAX_TOKENS (longest single answer) and MODEL_SETTINGS (JSON, e.g. {"temperature": 0.6}). Use -m local/MODEL_NAME."""

    def get_version_command(self):
        return f". {PLACE}/.nvm/nvm.sh; NODE_COMPILE_CACHE={PLACE}/cache pi --version"

    async def exec_as_agent(self, environment, command, env=None, **more):
        return await super().exec_as_agent(environment, command.replace("~/.nvm/", f"{PLACE}/.nvm/"), env={**ENV, **(env or {})}, **more)

    async def install(self, environment):
        model = self.model_name.split("/", 1)[1]
        config = {"providers": {"local": {"baseUrl": os.environ["MODEL_URL"], "api": "openai-completions", "apiKey": "none", "models": [{
            "id": model, "reasoning": True, "input": ["text"], "contextWindow": int(os.environ.get("MODEL_CONTEXT", 131072)), "maxTokens": int(os.environ.get("MODEL_MAX_TOKENS", 65536)),
            "samplingParams": json.loads(os.environ.get("MODEL_SETTINGS", "{}")),
            "compat": {"thinkingFormat": os.environ.get("MODEL_THINKING_FORMAT", "qwen-chat-template"), "supportsDeveloperRole": False, "maxTokensField": "max_tokens"}}]}}}
        version = self._version or VERSION
        get = f"{nvm_node_install_snippet()} && npm install -g @earendil-works/pi-coding-agent@{version}"
        pack = Path(__file__).with_name(f"pi-{version}-{platform.machine().replace('arm64', 'aarch64')}.tar.gz")  # made by pack_pi.sh
        if pack.exists():
            await environment.upload_file(pack, "/tmp/pi.tar.gz")
            get = "tar -xzf /tmp/pi.tar.gz -C ~ && rm /tmp/pi.tar.gz && . ~/.nvm/nvm.sh"
        await self.exec_as_root(environment, env={**ENV, "HOME": PLACE}, command=(
            f"set -eo pipefail; mkdir -p {PLACE}/agent {PLACE}/cache; {get} && pi --version && "
            f"printf %s {shlex.quote(json.dumps(config))} > {PLACE}/agent/models.json && chmod -R a+rwX {PLACE}/agent {PLACE}/cache"))
