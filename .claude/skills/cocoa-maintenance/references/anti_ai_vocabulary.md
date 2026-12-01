# Anti-AI vocabulary lists

RULE — read before writing or reviewing any prose: README text, Python
comments and docstrings, error messages, and commit messages. These are the
banned-word lists of the anti-AI prose rules (SKILL.md Section 3.6); the
sentence- and paragraph-level patterns stay in that section.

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
