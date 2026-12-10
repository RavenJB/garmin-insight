import { describe, expect, it } from "vitest";
import { pearsonCorrelation } from "./stats";

describe("pearsonCorrelation", () => {
  it("returns 1 for a perfect positive association", () => {
    expect(pearsonCorrelation([1, 2, 3], [2, 4, 6])).toBeCloseTo(1);
  });

  it("returns -1 for a perfect negative association", () => {
    expect(pearsonCorrelation([1, 2, 3], [6, 4, 2])).toBeCloseTo(-1);
  });

  it("returns null when the sample or variance is insufficient", () => {
    expect(pearsonCorrelation([1, 2], [2, 4])).toBeNull();
    expect(pearsonCorrelation([1, 1, 1], [2, 4, 6])).toBeNull();
  });

  it("rejects mismatched and non-finite observations", () => {
    expect(pearsonCorrelation([1, 2, 3], [1, 2])).toBeNull();
    expect(pearsonCorrelation([1, 2, Number.NaN], [1, 2, 3])).toBeNull();
  });
});
