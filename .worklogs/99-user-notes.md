# User Notes

**This is your personal scratchpad.** Claude will not modify this file unless you explicitly ask.

Use this space for:
- Random thoughts and ideas
- Prompts to try later
- Questions to explore
- Feature ideas not yet ready for design docs
- Rough sketches and brain dumps

---

## Scratchpad

[Your notes here...]

---
## Spike idea: Regime-aware parameter sensitivity (RF feature importance)
- Run grid sweep on each regime window (bear, recovery, bull, full)
- Build results matrix: combo_id × regime_window → expectancy_r
- Feed into scikit-learn RandomForestRegressor, extract feature importances
- Goal: identify which params are structurally robust vs. regime-tuned noise
- scikit-learn OK as spike dependency — do NOT add to main pipeline
- Implement as a Jupyter notebook spike, not a CLI tool
- Do after rolling window WF runs are analysed
