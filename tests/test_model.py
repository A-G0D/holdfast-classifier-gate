import unittest

import numpy as np

from holdfast.model import dataset, fit, predict, evaluate


class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.train, cls.test = dataset()

    def test_split(self):
        train, test = self.train[0], self.test[0]
        self.assertEqual((train.shape, test.shape), ((3823, 64), (1797, 64)))
        self.assertFalse(set(map(bytes, train)) & set(map(bytes, test)))

    def test_direct_distance_oracle(self):
        centers = fit(self.train, 8, 17)
        x = self.test[0][::17]
        direct = ((x[:, None, :] - centers) ** 2).sum(2).argmin(1) // 8
        np.testing.assert_array_equal(predict(x, centers), direct)

    def test_repeat_and_support(self):
        first = fit(self.train, 8, 17)
        second = fit(self.train, 8, 17)
        np.testing.assert_array_equal(first, second)
        result = evaluate(self.test, first)
        self.assertEqual(sum(map(sum, result["confusion"])), 1797)
        self.assertGreater(result["correct"], 1600)
