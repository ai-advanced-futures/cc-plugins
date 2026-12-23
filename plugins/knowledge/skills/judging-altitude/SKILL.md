---
description: Decides the altitude of one decision or fact - the level where it is recorded - PRD, domain model, ADR, system design, spec, code, or general knowledge - and gives the scope, reach and weight behind the verdict. Use when a decision could fit two levels, and for "is this an ADR", "where does this decision go", "is this the right altitude".
argument-hint: "[decision or fact]"
allowed-tools: Read, Grep, Glob
---

# Judge the altitude

Give 1 verdict for 1 decision or fact. This skill writes nothing.

The input is: **$ARGUMENTS**

When the input asks about 2 decisions or more, or is a record that holds several,
list them first. Then judge each one that could change alone.

## Step 1: write it as 1 sentence

Write what is decided, not why. Name the part that it binds, for example "Each
plugin copies shared code and imports none", not "copies are simpler". The
other sentences are its context: use them as evidence, and give no verdict for them.

## Step 2: the kind

Take the first row that fits.

| Question | Level |
|---|---|
| Does it say what the product must do for its user, why, or how it must behave as its user sees it, and would it stay true with a different implementation? A rule for a script, a session or an internal part is a technical choice. | `prd` |
| Does it say what a business term means, or set a rule of the business, an aggregate, a context boundary, or what a business event means? The fields and the format of an event are a technical choice. | `domain` |
| Is it a fact, not a choice of this project? | Step 5 |
| Does it only serve the build of 1 change, such as the order of the work or a step of the migration, and stop mattering after the merge? | `spec` |
| Is it a technical choice, or a rule for how the project works? | Step 3 |

## Step 3: scope, reach and weight

Judge the decision as if it is built in full, because most decisions are judged
before the build. Count the callers and the data that exist or that its plan names,
and not the ones that can come later. A decision that a later one replaced gets no
verdict: judge the later one. When the later one is absent, report
only that the decision is replaced.

1. **Scope.** Name the system, and the component that owns the choice. A component
   is a part that the system design names or would name: a service, a module with
   its own job, a role. A plugin or a repository holds many. The owner of a rule
   for many parts is the 1 place that defines it.
2. **Reach.** Yes when 1 of these is true. Name what is outside the owner. A group
   is a name, for example "each test file".
   - Other parts, files or records must obey it, also the ones to come.
   - Another component depends on it: an interface, a data format, or a shared
     resource. A component that the owner depends on is not reach.
3. **Weight.** Compare the decision with its best real alternative: the one that
   the record names, else the one that most people would choose. When the record
   names several, take the one that loses the least. Yes when a later change to
   that alternative does 1 of these. Name the alternative and the evidence.
   - **Data:** stored data must migrate, also files that a released version wrote
     in the repository of a user. Rows that the system deletes or can make again
     are not stored data. It is a no when the readers accept the old and
     the new form now.
   - **Callers:** callers that this project cannot change itself must change.
   - **Structure:** 3 or more named components or roles get another job. An edit
     of names, formats or texts is not a change of structure, also when it touches
     many files.
   - **Goal:** a stated goal fails. A goal is a need, a capability, a constraint
     or a metric of the PRD, or a quality scenario. The done criterion of a story,
     a process rule, and another decision are not goals.

Evidence that you cannot name is a no.

## Step 4: the technical level

| Reach | Weight | Level |
|---|---|---|
| yes | yes | `adr` |
| yes | no | `system-design`, as a convention or an interface |
| no | yes | `system-design` |
| no | no | `system-design` when the code does not show the reason, and a later author who does not know the reason can break something. Name what breaks. Else `code` |

`code` means: write no record and no comment.

## Step 5: a fact

`knowledge` when all 3 are true: a later task can use it, it has a source, and it
stays true after today. A dated measurement with its report stays true as a result
of that date. A memory or a rumor is not a source. Else `none`: record it nowhere.

## In doubt

Do the steps first. When a step still leaves 2 levels, choose the lower one. From
high to low: `prd`, `domain`, `adr`, `system-design`, `spec`, `knowledge`, `code`,
`none`. A record can move up later, when the evidence is there.

## Output

```
decision: <the sentence of step 1>
level: prd | domain | adr | system-design | spec | code | knowledge | none
scope: <the system, and the owner of the part>
reach: yes | no - <who outside the owner, or why nobody>
weight: yes | no - <the alternative, and the evidence or why it is cheap>
```

After `level:`, write only the name of the level, because the calling skill reads it.
For `prd`, `domain`, `spec`, `knowledge` and `none`, write only the system for scope,
and `not judged` for reach and weight.
