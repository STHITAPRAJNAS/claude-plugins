#!/usr/bin/env node
/**
 * Claude Code Google ADK Plugin - CLI Installer
 *
 * Usage:
 *   npx @claude-plugins/google-adk install          # Install to current project
 *   npx @claude-plugins/google-adk install --global # Install globally to ~/.claude
 *   npx @claude-plugins/google-adk uninstall        # Remove from current project
 *   npx @claude-plugins/google-adk list             # List installed components
 */

const fs = require('fs');
const path = require('path');
const os = require('os');

const PLUGIN_ROOT = path.join(__dirname, '..');
const CLAUDE_GLOBAL_DIR = path.join(os.homedir(), '.claude');
const CLAUDE_LOCAL_DIR = path.join(process.cwd(), '.claude');

const COLORS = {
  reset: '\x1b[0m',
  green: '\x1b[32m',
  yellow: '\x1b[33m',
  blue: '\x1b[34m',
  red: '\x1b[31m',
  bold: '\x1b[1m',
  cyan: '\x1b[36m',
};

function log(msg, color = 'reset') {
  console.log(`${COLORS[color]}${msg}${COLORS.reset}`);
}

function banner() {
  log('\n╔══════════════════════════════════════════════════════════╗', 'cyan');
  log('║     Claude Code — Google ADK Agent Development Plugin     ║', 'cyan');
  log('║         Skills • Subagents • Evals • Guardrails           ║', 'cyan');
  log('╚══════════════════════════════════════════════════════════╝\n', 'cyan');
}

function copyDir(src, dest) {
  if (!fs.existsSync(dest)) {
    fs.mkdirSync(dest, { recursive: true });
  }
  const entries = fs.readdirSync(src, { withFileTypes: true });
  for (const entry of entries) {
    const srcPath = path.join(src, entry.name);
    const destPath = path.join(dest, entry.name);
    if (entry.isDirectory()) {
      copyDir(srcPath, destPath);
    } else {
      fs.copyFileSync(srcPath, destPath);
    }
  }
}

function copyFile(src, dest) {
  const destDir = path.dirname(dest);
  if (!fs.existsSync(destDir)) {
    fs.mkdirSync(destDir, { recursive: true });
  }
  fs.copyFileSync(src, dest);
}

function mergeSettings(targetDir, pluginHooksPath) {
  const settingsPath = path.join(targetDir, 'settings.json');
  const pluginHooks = JSON.parse(fs.readFileSync(pluginHooksPath, 'utf8'));

  let existing = {};
  if (fs.existsSync(settingsPath)) {
    try {
      existing = JSON.parse(fs.readFileSync(settingsPath, 'utf8'));
    } catch {
      existing = {};
    }
  }

  // Deep merge hooks
  if (!existing.hooks) existing.hooks = {};
  for (const [event, handlers] of Object.entries(pluginHooks.hooks || {})) {
    if (!existing.hooks[event]) {
      existing.hooks[event] = handlers;
    } else {
      // Merge without duplicates by matching on matcher+command
      const existingKeys = new Set(
        existing.hooks[event].map(h => `${h.matcher}::${h.hooks?.map(x => x.command).join(',')}`)
      );
      for (const handler of handlers) {
        const key = `${handler.matcher}::${handler.hooks?.map(x => x.command).join(',')}`;
        if (!existingKeys.has(key)) {
          existing.hooks[event].push(handler);
        }
      }
    }
  }

  fs.writeFileSync(settingsPath, JSON.stringify(existing, null, 2));
}

function install(opts = {}) {
  banner();
  const isGlobal = opts.global || process.argv.includes('--global') || process.argv.includes('-g');
  const targetDir = isGlobal ? CLAUDE_GLOBAL_DIR : CLAUDE_LOCAL_DIR;
  const scope = isGlobal ? 'global (~/.claude)' : 'project (.claude/)';

  log(`Installing Google ADK plugin — ${scope}\n`, 'bold');

  // 1. Skills
  const skillsSrc = path.join(PLUGIN_ROOT, 'skills');
  const skillsDest = path.join(targetDir, 'skills');
  if (fs.existsSync(skillsSrc)) {
    copyDir(skillsSrc, skillsDest);
    log('  ✓ Skills installed', 'green');
  }

  // 2. Subagents
  const agentsSrc = path.join(PLUGIN_ROOT, 'agents');
  const agentsDest = path.join(targetDir, 'agents');
  if (fs.existsSync(agentsSrc)) {
    copyDir(agentsSrc, agentsDest);
    log('  ✓ Subagents installed', 'green');
  }

  // 3. Slash commands
  const cmdSrc = path.join(PLUGIN_ROOT, 'commands');
  const cmdDest = path.join(targetDir, 'commands');
  if (fs.existsSync(cmdSrc)) {
    copyDir(cmdSrc, cmdDest);
    log('  ✓ Slash commands installed', 'green');
  }

  // 4. Hooks (merge into settings.json)
  const hooksPath = path.join(PLUGIN_ROOT, 'hooks', 'settings-hooks.json');
  if (fs.existsSync(hooksPath)) {
    mergeSettings(targetDir, hooksPath);
    log('  ✓ Hooks merged into settings.json', 'green');
  }

  // 5. CLAUDE.md (project-level only, skip if exists)
  if (!isGlobal) {
    const claudeMdSrc = path.join(PLUGIN_ROOT, 'CLAUDE.md');
    const claudeMdDest = path.join(process.cwd(), 'CLAUDE.md');
    if (!fs.existsSync(claudeMdDest) && fs.existsSync(claudeMdSrc)) {
      copyFile(claudeMdSrc, claudeMdDest);
      log('  ✓ CLAUDE.md created (project root)', 'green');
    } else if (fs.existsSync(claudeMdDest)) {
      log('  ~ CLAUDE.md already exists — skipped (review manually)', 'yellow');
    }
  }

  // 6. Templates
  const tplSrc = path.join(PLUGIN_ROOT, 'templates');
  const tplDest = path.join(process.cwd(), 'adk-templates');
  if (fs.existsSync(tplSrc) && !isGlobal) {
    copyDir(tplSrc, tplDest);
    log('  ✓ ADK templates copied to ./adk-templates/', 'green');
  }

  log('\n✅ Google ADK plugin installed successfully!\n', 'green');
  log('Available slash commands:', 'bold');
  log('  /new-agent        — Scaffold a new Google ADK agent', 'blue');
  log('  /run-evals        — Run evaluation suite on your agent', 'blue');
  log('  /add-guardrail    — Add input/output guardrails', 'blue');
  log('  /adk-deploy       — Deploy agent to Vertex AI Agent Engine', 'blue');
  log('  /adk-review       — Full architecture review', 'blue');
  log('\nAvailable subagents (use via Agent tool or @agent-name):', 'bold');
  log('  adk-architect     — Designs multi-agent architectures', 'blue');
  log('  adk-builder       — Builds ADK agent code', 'blue');
  log('  adk-evaluator     — Runs evals and quality checks', 'blue');
  log('  adk-reviewer      — Code review + security + guardrails', 'blue');
  log('\nDocumentation: https://github.com/sthitaprajnas/claude-plugins\n', 'yellow');
}

function uninstall(opts = {}) {
  banner();
  const isGlobal = opts.global || process.argv.includes('--global') || process.argv.includes('-g');
  const targetDir = isGlobal ? CLAUDE_GLOBAL_DIR : CLAUDE_LOCAL_DIR;

  log(`Uninstalling Google ADK plugin from ${isGlobal ? 'global' : 'project'}...\n`, 'yellow');

  const dirs = ['skills', 'agents', 'commands'].map(d => path.join(targetDir, d));
  for (const dir of dirs) {
    if (fs.existsSync(dir)) {
      // Only remove files installed by this plugin (prefixed with adk-)
      const files = fs.readdirSync(dir).filter(f => f.startsWith('adk-') || f.startsWith('google-adk'));
      for (const f of files) {
        fs.rmSync(path.join(dir, f));
        log(`  ✓ Removed ${dir}/${f}`, 'yellow');
      }
    }
  }

  log('\n✅ Google ADK plugin uninstalled.\n', 'green');
}

function listInstalled() {
  banner();
  const dirs = [CLAUDE_GLOBAL_DIR, CLAUDE_LOCAL_DIR];
  for (const base of dirs) {
    const label = base === CLAUDE_GLOBAL_DIR ? 'Global (~/.claude)' : 'Project (.claude/)';
    log(`\n${label}:`, 'bold');
    for (const sub of ['skills', 'agents', 'commands']) {
      const dir = path.join(base, sub);
      if (fs.existsSync(dir)) {
        const files = fs.readdirSync(dir).filter(f => f.startsWith('adk-') || f.startsWith('google-adk'));
        if (files.length) {
          log(`  ${sub}/: ${files.join(', ')}`, 'blue');
        }
      }
    }
  }
  log('');
}

const command = process.argv[2] || 'install';
switch (command) {
  case 'install':   install();   break;
  case 'uninstall': uninstall(); break;
  case 'list':      listInstalled(); break;
  default:
    log(`Unknown command: ${command}`, 'red');
    log('Usage: npx @claude-plugins/google-adk [install|uninstall|list] [--global]');
    process.exit(1);
}
