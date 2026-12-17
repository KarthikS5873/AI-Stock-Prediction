import { test, expect } from "vitest";
import { renderToStaticMarkup as render } from "react-dom/server";
import { Stamp, Graph, money, pct, Load } from "./ui";
test("absent values remain missing", () => {
  expect(money(null)).toBe("—");
  expect(pct(0)).toBe("0%");
  expect(render(<Graph rows={[]} />)).toContain("No observations");
});
test("status and failure states", () => {
  expect(
    render(<Stamp feed={{ source: "AMFI", status: "stale" }} />),
  ).toContain("stale");
  expect(render(<Load req={{ error: "Offline" }} />)).toContain("Retry");
});
