import type { GarminActivity } from "./api";

export function pearsonCorrelation(left: number[], right: number[]): number | null {
  if (left.length !== right.length || left.length < 3) return null;
  if ([...left, ...right].some((value) => !Number.isFinite(value))) return null;

  const leftMean = left.reduce((sum, value) => sum + value, 0) / left.length;
  const rightMean = right.reduce((sum, value) => sum + value, 0) / right.length;
  let covariance = 0;
  let leftVariance = 0;
  let rightVariance = 0;

  for (let index = 0; index < left.length; index += 1) {
    const leftDelta = left[index] - leftMean;
    const rightDelta = right[index] - rightMean;
    covariance += leftDelta * rightDelta;
    leftVariance += leftDelta ** 2;
    rightVariance += rightDelta ** 2;
  }

  const denominator = Math.sqrt(leftVariance * rightVariance);
  return denominator === 0 ? null : covariance / denominator;
}

export function findSimilarActivities(
  activities: GarminActivity[],
  selected: GarminActivity,
  tolerance = 0.1,
): Array<{ activity: GarminActivity; distanceDifferencePercent: number }> {
  if (!selected.distance_m || selected.distance_m <= 0 || !Number.isFinite(tolerance) || tolerance < 0) {
    return [];
  }
  return activities
    .filter((activity) => activity.id !== selected.id && activity.distance_m != null && activity.average_speed_mps != null && activity.average_speed_mps > 0)
    .map((activity) => ({
      activity,
      distanceDifferencePercent: Math.abs(activity.distance_m! - selected.distance_m!) / selected.distance_m! * 100,
    }))
    .filter((item) => item.distanceDifferencePercent <= tolerance * 100)
    .sort((left, right) => left.distanceDifferencePercent - right.distanceDifferencePercent);
}
