import { test, expect } from "vitest";
import { renderToStaticMarkup as render } from "react-dom/server";
import { chartWindow, Stamp, Graph, money, pct, Load, Direction } from "./ui";

test("direction discloses the size of the historical test", () => {
  expect(render(<Direction />)).toContain("—");
  const signal = { label: "Down", accuracy: 0.51, n: 217 };
  const text = render(<Direction signal={signal} />);
  expect(text).toContain("Down");
  expect(text).toContain("51% correct on 217 historical forecasts");
  expect(text).not.toContain("confidence");
});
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

test("portfolio returns begin at the selected window", () => {
  const rows = [{ value: 0 }, { value: -0.2 }, { value: 0.2 }];
  const points = chartWindow(rows, 2, true);
  expect(points[0].value).toBe(0);
  expect(points[1].value).toBeCloseTo(0.5);
  expect(rows[1].value).toBe(-0.2);
});
