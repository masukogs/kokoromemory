import unittest
from server import TOPICS
class Topics(unittest.TestCase):
 def test_catalog(self):
  all_topics=sum(TOPICS.values(),[])
  self.assertEqual(len(all_topics),200)
  self.assertEqual(len(set(all_topics)),200)
  self.assertTrue(all(t.strip() and len(t)<100 for t in all_topics))
