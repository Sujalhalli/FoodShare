# Report and Presentation Content

## Abstract
FoodShare applies a Random Forest model to estimate food waste and provides a Flask-based surplus-food donation workflow. Docker and GitHub Actions provide repeatable deployment and CI verification.

## Introduction
Food overpreparation creates waste and unnecessary environmental and financial cost. The project helps planners estimate preparation quantities and recipients locate safe surplus food.

## Problem statement
Existing manual planning provides limited prediction or donation traceability.

## Objectives
- Predict waste from historical and event inputs
- Store prediction history and actual results
- Register donor surplus food
- Link eligible recipients with available food
- Containerize and automate verification

## Methodology
Data generation, preprocessing, model training, Flask validation, SQLite persistence, container packaging and CI testing.

## Advantages
- Repeatable Docker startup
- Separate donor and recipient workflows
- Persistent records and uploads
- Version control and CI
- Password hashing and session protection

## Limitations
- Synthetic training data
- No real-world accuracy evidence
- Manual browser testing pending
- No public deployment
- CI does not perform authenticated end-to-end browser testing

## Future scope
- Replace synthetic data with consented real measurements
- Retrain after actual records accumulate
- Add notifications and CSRF protection
- Add production monitoring and automated backups

## Conclusion
The implemented project demonstrates Flask development, machine learning, SQLite persistence, Docker, GitHub and CI. Real-world ML performance and browser UX require further validation.
