// Checks what the agent really did, not what it says it did: the leaves and tickets that
// changed must be exactly the ones in `config.expect` (an empty list = nothing may change).

export default function (_output, context) {
  const expected = [...context.config.expect].sort();
  const actual = context.providerResponse.metadata.changes;
  const pass = JSON.stringify(actual) === JSON.stringify(expected);
  const show = (list) => list.join("; ") || "nothing";
  return {
    pass,
    score: pass ? 1 : 0,
    reason: `Changed: ${show(actual)}. Expected: ${show(expected)}`,
  };
}
