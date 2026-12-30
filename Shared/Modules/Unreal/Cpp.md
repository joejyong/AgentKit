# C++ review

Check only first-party files in this task. Run the project's selected formatter in check mode on the exact paths. Review vertical whitespace by hand even after a clean result. The optional bundled clang-format 19.1.5 profile uses style 1.0.2. Invoke it explicitly only where adopted.

## Layout

- Use tabs for block and continuation indentation, displayed as four columns.
  Continuations normally add one indentation level. The formatter may use spaces
  for alignment within an expression. Do not manually align unrelated assignments.
- Use Allman braces on separate lines for declarations and control flow. Use braces even for
  single-statement control-flow bodies in new code. Formatting does not insert or
  remove braces in existing code. Initializer lists follow the formatter's layout.
- Write pointers and references as `UObject* Object` and `const FThing& Thing`.
- Use 140 columns as the normal wrapping limit. Keep simple signatures, calls,
  conditions, and ternaries on one line when they fit. Split earlier when the
  expression is difficult to follow. Related arguments may share a continuation.
- Use `if (` and `switch (`. Normally keep one blank line between groups.
  A second may separate distinct header groups. Do not add blank lines
  just inside braces. Remove trailing whitespace and end the file with a newline.
- Treat meaningful blank-line grouping as required source style. In headers,
  keep each `UFUNCTION`, `UPROPERTY` or other reflection macro directly attached
  to its declaration. Leave one blank line before the next reflected declaration or
  different member group. Keep closely related unannotated declarations together.
- Preserve the project encoding, line endings and literal contents. Follow the active formatter settings.

Group declarations with their related setup, close to where they are used. Do not
move every local variable to the top of a function or reorder statements for
appearance. Comments should explain intent, constraints, or surprising behavior.

### Vertical whitespace

Give each step in a function its own paragraph. Leave one blank line between steps. Apply the same rule inside nested blocks.

- Put a standalone `Super::` call in its own paragraph. Preserve its position in the execution order.
- Group declarations, initialisations and assignments by what they accomplish. Keep related lines together even when some locals are `const` and others are mutable.
- Give a call or assignment that performs a separate action its own paragraph.
- Give a `return` its own paragraph whenever another statement precedes it in the same block. This applies to final returns, early exits and lambdas. Leave a return that is the first statement directly after the opening brace, case label or unbraced guard.
- Start each new branch or loop (`if`, `switch`, `for`, `while`, `do`) with a blank line if another statement precedes it in the same block. This applies even when the preceding line sets up the condition. Keep any leading comment with its statement.
- Leave one blank line between a completed guard, branch or loop and the next statement. Keep `else if`, `else`, `catch` and the closing `while` of a `do` loop attached to their block.

Separate component setup, visuals, movement and asset initialisation when they
serve different purposes. The following HUD example illustrates the grouping rule.

```cpp
void AExampleHUD::DrawHUD()
{
	Super::DrawHUD();

	const APawn* PlayerPawn = GetOwningPawn();
	const bool bInteractive = PlayerPawn && !bMenuOpen;

	AActor* Focus = nullptr;
	const bool bShowPrompt = bInteractive && QueryInteraction(*PlayerPawn, Focus);

	SetFocusOutline(Focus);

	if (!bShowPrompt || !Focus)
	{
		HidePrompt();

		return;
	}

	DrawPrompt(*Focus);
}
```

In this example, `QueryInteraction` sets `Focus` and returns whether to show a prompt.
Those two locals belong together. `SetFocusOutline` runs before the guard so it
can clear the previous outline even when the prompt is hidden.
