import { describe, expect, it } from "vitest";
import { meanAvailable, periodDelta } from "./period";

describe("period comparisons", () => {
  it("averages only measured finite values", () => {
    expect(meanAvailable([10, null, 20, Number.NaN, undefined])).toBe(15);
    expect(meanAvailable([null, undefined])).toBeNull();
  });

  it("formats positive and negative differences with units", () => {
    expect(periodDelta(8, 7.5, "h")).toBe("Δ +0.5 h vs période précédente");
    expect(periodDelta(50, 54, "bpm", 0)).toBe("Δ -4 bpm vs période précédente");
  });

  it("does not invent a comparison when either period lacks measurements", () => {
    expect(periodDelta(7, null, "h")).toBe("Comparaison indisponible");
    expect(periodDelta(null, null, "h")).toBe("Comparaison indisponible");
  });
});
