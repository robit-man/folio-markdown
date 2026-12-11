# Markdown sample

Use **bold** to emphasize an important point and *italics* to introduce a term. Use inline code for commands like `git status` or filenames like `notes.md`.

## Lists

A numbered list works well for a sequence of steps.

1. Create a new document.
2. Add headings to organize your notes.
3. Switch to preview to review the result.

Use bullets when the order can change.

- Meeting notes
- Reading lists
- Project plans

> Keep related ideas under the same heading.

## Tables

| Format | When to use it |
| --- | --- |
| Heading | Divide a document into sections. |
| List | Group related items or steps. |
| Table | Compare entries with the same fields. |

## Code

A fenced code block keeps indentation and line breaks.

```python
notes = ["Draft", "Review", "Publish"]
for step in notes:
    print(step)
```

## Diagrams

A Mermaid sequence diagram shows how participants exchange messages.

```mermaid
sequenceDiagram
    participant W as Writer
    participant E as Editor
    participant R as Reader
    W->>E: Submit the draft
    E-->>W: Send feedback
    W->>E: Share the revision
    E->>R: Publish the guide
```

Read the [CommonMark guide](https://commonmark.org/help/) for more examples.
