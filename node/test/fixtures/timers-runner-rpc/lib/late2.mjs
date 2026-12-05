// loaded only by a dynamic import() during a hook or a test: Vitest's module runner fetches it from the main process
import { step } from './chain2.mjs';
export const late = () => step('late2');
