// Plays one recorded review back: guess, then see the line the agent pointed at.
(async () => {
  const $ = (id) => document.getElementById(id);
  const run = await fetch("data/example.json").then((r) => r.json());
  const NAMES = { true: "True", false: "Made up", unknown: "Cannot be checked" };
  const FOUND = { proven: "true", contradicted: "false", not_shown: "unknown" };
  const buttons = [...document.querySelectorAll("#answers button")];
  let at = 0, right = 0;

  const show = () => {
    const c = run.claims[at];
    $("count").textContent = `Line ${at + 1} of ${run.claims.length}. You have ${right} right.`;
    $("claim").textContent = c.claim;
    $("reveal").hidden = true;
    $("answers").hidden = false;
    buttons.forEach((b) => { b.disabled = false; b.removeAttribute("aria-pressed"); });
  };

  const proof = (e) => {
    const f = document.createElement("figure"), cap = document.createElement("figcaption");
    f.append(cap);
    if (e.file) {
      const a = document.createElement("a");
      a.className = "inline-link"; a.target = "_blank"; a.rel = "noopener";
      a.href = `https://github.com/${run.repo}/blob/${run.commit}/${e.file}#L${e.line}`;
      a.textContent = `${e.file}, line ${e.line}`;
      const code = document.createElement("div");
      code.className = "code"; code.textContent = e.quote;
      cap.append(a); f.append(code);
    } else cap.textContent = `Searched every file for: ${e.search.split("|").join(", ").replace(".?", " ")}. Nothing found.`;
    return f;
  };

  buttons.forEach((b) => b.addEventListener("click", () => {
    const c = run.claims[at], ok = b.dataset.say === c.truth;
    right += ok;
    buttons.forEach((x) => { x.disabled = true; });
    b.setAttribute("aria-pressed", "true");
    $("stamp").textContent = NAMES[FOUND[c.found]];
    $("stamp").classList.toggle("bad", c.found === "contradicted");
    $("you").textContent = ok ? "You got it, and so did the AI." : `You said: ${NAMES[b.dataset.say].toLowerCase()}. The AI got it right by opening the files.`;
    $("why").textContent = c.why;
    $("proof").replaceChildren(...c.evidence.map(proof));
    $("next").textContent = at + 1 < run.claims.length ? "Next line" : "See your score";
    $("count").textContent = `Line ${at + 1} of ${run.claims.length}. You have ${right} right.`;
    $("reveal").hidden = false;
    $("next").focus({ preventScroll: true });
  }));

  $("next").addEventListener("click", () => {
    if (++at < run.claims.length) { show(); $("claim").scrollIntoView({ block: "center" }); return; }
    if (at > run.claims.length) { at = 0; right = 0; show(); return; }
    $("count").textContent = "Your score";
    $("claim").textContent = `You got ${right} of ${run.claims.length}. The AI got all ${run.claims.length} in this run.`;
    $("answers").hidden = true;
    ["stamp", "you", "why"].forEach((id) => { $(id).textContent = ""; });
    $("proof").replaceChildren();
    $("next").textContent = "Play again";
    $("claim").scrollIntoView({ block: "center" });
  });
  show();
})();
