import { test, expect } from "vitest";
test("a late switch: the child module is imported inside the test", async () => {
  const cp = await import("node:child_process");
  expect(cp.spawnSync(process.execPath, ["-e", "1"]).status).toBe(0);
});
