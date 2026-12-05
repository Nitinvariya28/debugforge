export interface RankInfo {
  tier: string;
  rankLetter: "E" | "D" | "C" | "B" | "A" | "S";
  division: number;
  level: number;
  currentFloorXp: number;
  nextRankXp: number;
  progressPct: number;
  color: string;
  badgeTone: "neutral" | "cyan" | "blue" | "pass" | "medium" | "critical";
}

const RANK_BANDS = [
  { tier: "RECRUIT", rankLetter: "E" as const, minXp: 0, maxXp: 500, color: "#9FB0D1", badgeTone: "neutral" as const },
  { tier: "TRIAGER", rankLetter: "D" as const, minXp: 500, maxXp: 1500, color: "#38BDF8", badgeTone: "blue" as const },
  { tier: "BUG HUNTER", rankLetter: "C" as const, minXp: 1500, maxXp: 3500, color: "#00E5FF", badgeTone: "cyan" as const },
  { tier: "SENTINEL", rankLetter: "B" as const, minXp: 3500, maxXp: 7000, color: "#10E588", badgeTone: "pass" as const },
  { tier: "ARCHITECT", rankLetter: "A" as const, minXp: 7000, maxXp: 12000, color: "#FFB800", badgeTone: "medium" as const },
  { tier: "GRANDMASTER", rankLetter: "S" as const, minXp: 12000, maxXp: 25000, color: "#8B5CF6", badgeTone: "critical" as const },
];

export function computePlayerRank(totalXp: number): RankInfo {
  const safeXp = Math.max(0, totalXp || 0);
  const level = Math.floor(safeXp / 250) + 1;
  let band = RANK_BANDS[0];
  for (const b of RANK_BANDS) {
    if (safeXp >= b.minXp) {
      band = b;
    }
  }
  const span = Math.max(1, band.maxXp - band.minXp);
  const within = Math.min(span, Math.max(0, safeXp - band.minXp));
  const progressPct = Math.min(100, Math.round((within / span) * 100));
  const division = Math.min(3, Math.floor((within / span) * 3) + 1);

  return {
    tier: band.tier,
    rankLetter: band.rankLetter,
    division,
    level,
    currentFloorXp: band.minXp,
    nextRankXp: band.maxXp,
    progressPct,
    color: band.color,
    badgeTone: band.badgeTone,
  };
}
