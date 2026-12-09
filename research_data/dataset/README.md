# Synthetic research and testing data

These CSV files are generated fictional examples, not real user or participant records.

- `01_notification_dataset_150.csv`: 150 example notifications, with 50 assigned to each of High, Medium, and Low. The priority labels are example user-assigned labels, not universal semantic truth.
- `02_user_preference_profiles_50.csv`: 50 fictional category-preference profiles.
- `03_user_study_synthetic_50.csv`: 50 fabricated participant-like rows for testing analysis workflows only.

**Research integrity:** Do not report the third file as actual study participants, observed usability results, or experimental evidence. Replace it with data collected from real participants under instructor approval and informed consent. The application itself uses its SQLite database (`notifications.db`) for live settings, notifications, and feedback; it does not automatically import these CSVs.
