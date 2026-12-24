import { readFileSync } from 'node:fs';

export const inject = ['systemPrompt'];

// Standard Schema interface (the contract zod satisfies): cordis calls
// Config['~standard'].validate(config) synchronously and expects
// { value } on success or { issues } on failure.
export const Config = {
  '~standard': {
    version: 1,
    vendor: 'dsh-personality',
    validate(value) {
      if (value === undefined || value === null) return { value: {} };
      if (typeof value !== 'object' || Array.isArray(value)) {
        return { issues: [{ message: 'config must be an object' }] };
      }
      const out = {};
      for (const key of Object.keys(value)) {
        if (key !== 'path' && key !== 'order') {
          return { issues: [{ message: `unknown config field: ${key}` }] };
        }
      }
      if (value.path !== undefined && value.path !== null) {
        if (typeof value.path !== 'string' || !value.path.trim()) {
          return { issues: [{ message: 'config.path must be a non-empty string' }] };
        }
        out.path = value.path.trim();
      }
      if (value.order !== undefined && value.order !== null) {
        if (typeof value.order !== 'number' || !Number.isFinite(value.order)) {
          return { issues: [{ message: 'config.order must be a finite number' }] };
        }
        out.order = value.order;
      }
      return { value: out };
    },
  },
};

const HEADER = 'You are operating under a personality overlay. Follow it alongside your standing instructions.';
const FOOTER = 'If the workspace root contains its own Personality.md, read it and apply it as an additional overlay; AGENTS.md wins conflicts.';

function resolvePath(config) {
  const raw = config?.path;
  if (!raw) return new URL('./universal-personality.md', import.meta.url);
  if (raw.startsWith('/') || raw.startsWith('~')) return raw;
  return new URL(`./${raw}`, import.meta.url);
}

export function apply(ctx, config) {
  const target = resolvePath(config);
  let text;
  try {
    text = readFileSync(target, 'utf8').trim();
  } catch (err) {
    ctx.logger?.warn?.(
      `personality-injector: cannot read overlay at ${target} (${err.code || err.message}); session starts without it`,
    );
    return;
  }
  if (!text) {
    ctx.logger?.warn?.(`personality-injector: overlay at ${target} is empty; session starts without it`);
    return;
  }
  const section = `${HEADER}\n\n${text}\n\n${FOOTER}`;
  ctx.systemPrompt.section({
    name: 'personality-overlay',
    order: config?.order ?? 10250,
    text: section,
  });
}
