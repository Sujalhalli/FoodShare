# Viva Questions

1. **What is FoodShare?** A Flask system for predicting food waste and sharing safe surplus food.
2. **Why is prediction needed?** It estimates waste before meal preparation.
3. **What is Flask?** A Python web framework.
4. **What is SQLite?** A lightweight file-based relational database.
5. **Why SQLite?** It requires little setup and suits this mini-project.
6. **What does Random Forest predict?** Estimated food waste in kilograms.
7. **What is a random forest?** An ensemble of decision trees.
8. **What is Joblib used for?** Saving and loading the trained model.
9. **What are model features?** Historical preparation, people and waste, plus expected people, meal, day, event, weather and attendance.
10. **What is a synthetic dataset?** Generated assumption-based training data.
11. **Why is it not proof of real accuracy?** It does not contain measured real-kitchen observations.
12. **What is Gunicorn?** A Python WSGI production server.
13. **What is Docker?** A platform for packaged, repeatable applications.
14. **What is an image?** A read-only application package used to create containers.
15. **What is a container?** A running instance of an image.
16. **What is Docker Compose?** A tool for defining and running multi-container or configured application services.
17. **What is a Dockerfile?** Instructions used to build an image.
18. **What is `.dockerignore`?** A Docker context exclusion file.
19. **What is a bind mount?** A host directory visible inside a container.
20. **Why persist SQLite?** Containers may be recreated; host storage preserves records.
21. **Why persist uploads?** Profile and donation images must survive container recreation.
22. **What is a Docker health check?** A container status test for service readiness.
23. **What does this health check test?** HTTP availability of the homepage.
24. **What is Git?** Distributed version-control software.
25. **What is GitHub?** A hosted Git repository and collaboration platform.
26. **What is a repository?** Versioned project storage.
27. **What is a commit?** A saved project snapshot.
28. **What is `main`?** The primary branch used here.
29. **What is origin?** The configured upstream Git remote.
30. **What is a pull?** Download and merge remote changes.
31. **What is a push?** Upload local commits.
32. **What is a pull request?** A proposed merge for team review.
33. **What is GitHub Actions?** GitHub-hosted CI automation.
34. **What is CI?** Continuous integration: automatic build and testing after repository changes.
35. **What does the workflow build?** A temporary Docker image.
36. **What does the workflow test?** Routes, database initialization and model loading/prediction.
37. **Does CI deploy publicly?** No.
38. **Why use a temporary database in CI?** It prevents private records and test contamination.
39. **How are passwords stored?** Werkzeug password hashes, not plain text.
40. **How are protected routes secured?** Session checks redirect unauthenticated users.
41. **How are uploads validated?** File type and image signatures are checked with size limits.
42. **Why use `.gitignore`?** To avoid committing private files and generated artifacts.
43. **What private files are excluded?** `.env`, databases, data, uploads and virtual environments.
44. **What is a CSRF limitation?** The project should be hardened with CSRF protection before public production use.
45. **What is the current account deletion behavior?** An authenticated user can delete their account and connected profile records.
46. **What is concurrent SQLite startup?** Multiple Gunicorn workers can initialize the database concurrently.
47. **How was concurrent startup fixed?** Database startup uses `BEGIN IMMEDIATE`; migrations also inspect existing columns.
48. **What is clean-clone startup risk?** An absent database file must not become a directory from a file bind mount.
49. **How was clean-clone startup fixed?** Compose mounts `./data/`, and `get_db()` creates the parent directory.
50. **What are future improvements?** Real measured training data, retraining, CSRF protection, audit logs, notifications and production hosting.
