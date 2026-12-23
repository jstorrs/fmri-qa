import { webConfig } from '@mr-qa/web-kit/build/vite.mjs';

// The pages and what each carries are in build.json.
export default webConfig(import.meta.dirname);
