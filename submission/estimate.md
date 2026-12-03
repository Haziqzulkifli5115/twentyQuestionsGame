# Cost and latency estimate

> Fill this in after running the report (see DEVELOPING.md, "Cost and speed report").
> Replace every `____` with your own numbers from `submission/cost_report.md`, and rewrite the sentences in your own words.

## The run

- **Model:** `____`
- **Date of the run:** ____
- **Games played:** ____ (each: 18 questions, 1 hint, 1 correct guess = 19 paid model calls)
- **Prices used:** $____ per million input tokens, $____ per million output tokens (from the OpenAI pricing page on ____)

## Latency

- **Average AI response per question:** ____ s (95th percentile: ____ s).
- **What it feels like:** ____ (for example: "about a second, so the Oracle feels like it is thinking but never stalls; the slowest answers, around the 95th percentile, are noticeable but still under ____ s").
- **A full 20-move game** spends about ____ s waiting for the model in total.

## Cost

- **Average cost per game:** $____
- **100 games:** $____ (average × 100)
- **1,000 games:** $____ (average × 1,000)

This average is the figure quoted in README.md.

## One idea to lower cost or latency

____ (for example: shorten the host prompt by sending only the facts instead of the full rules every time. Input tokens are most of each call, so cutting the prompt by about ____ % should cut the cost per game by roughly the same share, and slightly reduce latency.)
