// Sequential Reviewer — OpenCode + OMLX local agent loop

import * as sandcastle from "@ai-hero/sandcastle";
import { docker } from "@ai-hero/sandcastle/sandboxes/docker";

const MAX_ITERATIONS = 10;
const AGENT_MODEL = "omlx/Ornith-1.0-9B-mlx-4Bit";

const hooks = {
  sandbox: {
    onSandboxReady: [
      { command: "command -v opencode && opencode --version" },
      { command: "command -v rg && rg --version" },
      { command: "mkdir -p ~/.config/opencode" },
      { command: "cp .sandcastle/opencode.json ~/.config/opencode/opencode.json" },
      { command: "npm install" },
    ],
  },
};

const copyToWorktree = ["node_modules"];

const sandboxProvider = docker({
  mounts: [{ hostPath: "./shared", sandboxPath: "/shared" }],
  env: { OPENCODE_DISABLE_CLAUDE_CODE: "1" },
});

for (let iteration = 1; iteration <= MAX_ITERATIONS; iteration++) {
  console.log(`\n=== Iteration ${iteration}/${MAX_ITERATIONS} ===\n`);
  const branch = `sandcastle/sequential-reviewer/${Date.now()}`;
  const sandbox = await sandcastle.createSandbox({
    branch,
    sandbox: sandboxProvider,
    hooks,
    copyToWorktree,
  });

  try {
    const implement = await sandbox.run({
      name: "implementer",
      maxIterations: 1,
      agent: sandcastle.opencode(AGENT_MODEL, { agent: "build" }),
      promptFile: "./.sandcastle/implement-prompt.md",
    });

    if (!implement.commits.length) {
      console.log("Implementation agent made no commits. Stopping.");
      break;
    }

    await sandbox.run({
      name: "reviewer",
      maxIterations: 1,
      agent: sandcastle.opencode(AGENT_MODEL, { agent: "build" }),
      promptFile: "./.sandcastle/review-prompt.md",
      promptArgs: { BRANCH: branch },
    });
  } finally {
    await sandbox.close();
  }
}

console.log("\nAll done.");
