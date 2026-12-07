# Anti-AI vocabulary and prose patterns

RULE — read before writing or reviewing any prose: README text, Python
comments and docstrings, error messages, and commit messages. These are the
banned-word lists and the sentence- and paragraph-level patterns of the
anti-AI prose rules (SKILL.md Section 3.6).

## Vocabulary bans

- do not use `thereby`;
- do not use `commendable`, `innovative`, `meticulous`, `intricate`,
  `notable`, or `versatile` as adjectives;
- replace decorative `delve`, `crucial`, `comprehensive`, `notably`,
  `underscores`, `highlights`, `showcases`, `sheds light on`,
  `leveraging`, and `utilize` with the fact they were trying to
  decorate;
- keep `robust`, `robustness`, and other domain terms when they carry
  a precise technical meaning;

## Hard-zero words

Prohibited in all prose. An exact command, code identifier,
external title, or quotation may contain one only when changing it
would make the reference false; name every such exception.

    commendable    comprehensive   crucial        crucially
    delve          delves          delving        dwelve
    innovative     intricate       meticulous     multifaceted
    notable        notably         pivotal        thereby
    transformative versatile
    fixture        fixtures

These forms are prohibited for the same reason:

    showcase   showcases   showcasing
    underscore underscores underscoring
    unveil     unveils     unveiling

## Hard-zero phrases

    as an AI                     it is worth noting
    certainly, here is           plays a crucial role
    complex interplay            provides valuable insights
    deeper understanding         sheds light on
    evolving landscape           stands as a testament
    future work should explore   taken together, these results
    important implications       the realm of
    it is important to note      valuable insights

Also remove bot closers and chat residue such as "I hope this helps",
"Let me know if you would like", "Here is the revised version",
"In conclusion", and "Overall" when they merely end a generated
answer.

## Decorative vocabulary to replace

These words and phrases usually hide a simpler verb or a missing
fact. Replace them unless a literal technical meaning is identified:

    actionable insights          landscape
    advance our understanding    leverage
    at the forefront             meaningful
    broader implications         nuanced
    cornerstone                  offer insights
    cutting-edge                 pave the way
    dynamic                      poised to
    ecosystem                    powerful
    elevate                      realm
    empower                      roadmap
    enhance                      seamless
    facilitate                   state-of-the-art
    foster                       streamline
    harness                      synergy
    holistic                     tapestry
    impactful                    unlock
    in order to                  utilize
    in the context of            valuable
    insightful                   vibrant
    journey                      within the context of

Prefer `use` to `utilize` or `leverage`. Prefer `is` to `serves as`.
Prefer the name of the operation to `streamline`, `enhance`, or
`facilitate`. These generated-sounding phrases are also banned unless
they are literal names or technically necessary:

- "It is important to note", "It is worth noting", "This is important
  because", and "A few points should be noted";
- "plays a crucial role", "serves as", "stands as", "acts as", and
  "represents a key step" when the plain verb `is`, `uses`, `checks`,
  or `runs` says the fact;
- `rich`, `vibrant`, `pivotal`, `transformative`, `cutting-edge`,
  `state-of-the-art`, `multifaceted`, `nuanced`, `evolving landscape`,
  `ecosystem`, `realm`, `tapestry`, and `cornerstone` as praise;
- "valuable insight", "meaningful contribution", "important
  implication", "deeper understanding", "comprehensive perspective",
  and "future work should explore";
- `unlock`, `foster`, `enhance`, `streamline`, `empower`,
  `facilitate`, `harness`, and `unveil` when a concrete verb names
  the operation;
- `Moreover`, `Furthermore`, `Additionally`, `Notably`, `Importantly`,
  `Consequently`, `Taken together`, and `Overall` when they merely
  make a paragraph sound connected.

Do not replace one banned phrase with a synonym that performs the same
empty job. Delete the decoration or write the missing fact.

## Replace generic praise with checkable facts

Use concrete actors and verbs. "The watcher moves the file" is easier
to check than "a filesystem transition occurs." "`--cycle 2` admits no
more than two tickets" carries more information than "this provides
useful runtime control." The following claims need evidence or
removal:

- `easy`, `simple`, `intuitive`, `automatic`, `safe`, `fast`,
  `lightweight`, `flexible`, `powerful`, `production-ready`,
  `seamless`, `complete`, and `supported`;
- "handles errors", "works out of the box", "uses best practices",
  "improves performance", and "provides a better experience";
- "standard approach", "conventional method", or "robust workflow"
  without the exact algorithm, version, condition, test, or failure
  behavior.

For example, replace "safe automatic shutdown" with the actual
condition: "The watcher stops starting jobs, waits for jobs already
running, and then prints the Ctrl-C countdown." Replace "fast" with a
measured time and machine, or remove the claim.

## Sentence-level patterns

Look for repeated patterns across a changed section: many
medium-length sentences with the same shape; paragraphs sharing an
announce-explain-caveat-summary arc; repeated "This suggests",
"While X, Y", or "By doing X, we Y" openings; repeated endings such
as ", highlighting" or ", underscoring"; abstract nouns where a
person or program could act; roadmap sentences that announce, perform,
and recap a simple step.

Check the em dash. Inside a sentence it is the punctuation a reader
notices first, and a passage that reaches for it repeatedly reads as
machine-written rhythm. Use the mark that carries the join: a colon
when what follows restates the clause before it, a comma for an
appositive, parentheses for a true aside, a full stop when two
statements were welded together. The em dash keeps one job:
separating a label from its body in a list entry, table cell, or
heading. More than one sentence-interrupting dash in a changed
section requires review, of the unspaced `word—word` form as well as
the spaced one.

Check these sentence shapes explicitly (three or more rhetorical uses
in one section require a rewrite as direct statements; `thereby` is
banned outright):

1. `This suggests/indicates/demonstrates/highlights that ...`
2. `While X, Y ...`
3. `By doing X, we Y ...`
4. `X, thereby Y ...`
5. `X, highlighting/indicating/reinforcing Y ...`
6. `Although X, it is important to note Y ...`
7. `Not only X, but also Y ...`
8. `X does not merely do A; it also does B ...`

Check abstract-noun stacking: "The validation of the configuration
enables the identification of the availability of the route" hides
every actor; write "The watcher checks the configuration and reports
whether the route is available." Four or more nearby nouns ending in
`-tion`, `-ment`, `-ity`, `-ance`, `-ence`, `-ness`, or `-ization`
require review. Plain noun chains hide the actor too: write "the
setting that refines the radial integral", not "the non-Limber radial
integration boost setting". As a soft goal, avoid an -ing opener whose
actor is unclear ("This routine rebuilds the table", not "Calling this
routine triggers table recalculation"); a clear one ("Running the scan
takes two hours") is fine. Check hedge stacking: two or more of `may`, `might`,
`could`, `appears`, `potentially`, `somewhat` in one sentence usually
mean the actual condition is unstated; state the condition itself:
"The scan fails only when X" or "No test covers X." Delete fillers
that carry no fact: `basically`, `essentially`, `arguably`,
`honestly`. One adjective per noun is usually enough: "a thin bin",
not "a thin, narrow, sharp bin". Check causal words: `therefore`,
`thus`, `hence`, `consequently` must connect facts that actually
prove the conclusion.

## Paragraph-level and formatting patterns

Generated paragraphs repeat a five-part arc: announce, explain
broadly, add one detail, add a balanced caveat, summarize. Short,
uneven paragraphs are normal in a README; repeating the polished arc
across a section buries the action. Do not add a roadmap sentence
before every table or example ("The next section explores...", "We
now examine..."). Do not announce, show, and then recap a command
whose result is already clear; use the space to say where to run it,
what it changes, and what the output means.

Keep three items when there are exactly three real items; do not
reshape two or four facts into three for rhythm. In FAQ appendices,
answer the heading directly; no "What does this mean? The answer lies
in...". Bold lead-ins, colons, semicolons, parentheses, passive
voice, and complete sentences are not AI evidence by themselves;
review repetition and reader cost. Do not rotate through synonyms to
avoid repeating the correct term: if the code calls it a watcher,
keep calling it a watcher.
