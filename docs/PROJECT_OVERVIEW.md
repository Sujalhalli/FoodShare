# Project Overview

## Project title
FoodShare – A Containerized AI-Based Food Waste Prediction and Surplus Food Donation System

## Abstract
FoodShare is a Flask mini-project that predicts likely food waste using a trained Random Forest model and helps registered donors redistribute surplus food to NGOs or orphanages. It combines user accounts, predictions, profile management, surplus-food records, SQLite storage, Docker containers and GitHub Actions CI.

## Problem
Food can be overprepared or discarded even when it remains safe and usable. FoodShare reduces planning waste and provides a simple record of surplus-food availability and requests.

## Implemented features
- Donor and recipient registration/login
- Password hashing and session protection
- User profile editing and profile-photo upload
- Food-waste prediction and prediction history
- Actual waste recording and prediction feedback
- Surplus-food registration and food-photo upload
- Public or specific-recipient donation availability
- Donation request and donated-status updates
- Dashboard, donations, about/contact and account deletion

## ML status
The application loads `food_waste_model.pkl` and uses a scikit-learn pipeline with a Random Forest regressor. The current public dataset is synthetic demonstration data and must not be described as measured real-kitchen accuracy.

## Limitations
- The synthetic dataset does not prove real-world accuracy.
- Browser/mobile visual testing remains manual.
- The repository does not deploy a public website.
- CI tests routes and core services; they do not replace authenticated browser testing.
