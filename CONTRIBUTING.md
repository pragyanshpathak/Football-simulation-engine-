# Contributing

Contributions are welcome! To contribute to this repository:

1. **Pull / Sync `main`**:
   ```bash
   git checkout main
   git pull origin main
   ```
2. **Create a feature branch**:
   ```bash
   git checkout -b feat/your-feature-name
   ```
3. **Make your changes** and verify everything compiles and passes tests:
   ```bash
   python -m py_compile football.py manager_mode_career_3.py stadium/stadiums.py stadium/stadium_components.py stadium/colors.py legacy/host.py legacy/join.py
   python -m unittest discover -s tests -v
   ```
4. **Commit and push** your branch:
   ```bash
   git add .
   git commit -m "Describe your change"
   git push -u origin feat/your-feature-name
   ```
5. **Open a Pull Request (Merge Request)** against `main` describing what changed and how you tested it.
