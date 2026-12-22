// Expression cues are approximate. No identity, diagnosis, or emotion claim.
function classify(scores) {
  if (!scores) return null;
  const v = name => Number.isFinite(scores[name]) ? scores[name] : 0;
  const smile = (v('mouthSmileLeft') + v('mouthSmileRight')) / 2;
  const frown = (v('mouthFrownLeft') + v('mouthFrownRight')) / 2;
  const brow = (v('browDownLeft') + v('browDownRight')) / 2;
  if (smile >= .55) return 'playful';
  if (frown >= .40 || (brow >= .65 && smile < .20)) return 'caring';
  return 'chill';
}
module.exports = { classify };
