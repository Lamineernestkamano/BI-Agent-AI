import unittest

import pandas as pd

from app.question_recommender import recommend_questions


class TestQuestionRecommender(unittest.TestCase):

    def test_recommends_relevant_questions(self):
        df = pd.DataFrame({
            "sales": [10, None, 30],
            "region": ["North", "North", "South"],
        })

        questions = recommend_questions(df)

        self.assertTrue(any("manquantes" in question for question in questions))
        self.assertTrue(any("sales" in question for question in questions))
        self.assertTrue(any("region" in question for question in questions))
        self.assertLessEqual(len(questions), 5)


if __name__ == "__main__":
    unittest.main()
