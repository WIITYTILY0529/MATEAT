import base64
import unittest
from mateat.diet import validate_profile, preferred_minutes
from mateat.errors import InputError

class ProfileOptionsTest(unittest.TestCase):
    def test_custom_time_roundtrip_and_limit(self):
        result=validate_profile({'name':'미나','time':'45분 이내','time_options':['45분 이내','45분 이내','90분 이내']})
        self.assertEqual(result['time_options'],['45분 이내','90분 이내'])
        self.assertEqual(preferred_minutes(result['time']),45)
        for value in ['0분 이내','1441분 이내','7.5분 이내',None]:
            with self.subTest(value=value), self.assertRaises(InputError):
                validate_profile({'name':'미나','time':value})

    def test_photo_clear_and_invalid_sources(self):
        image='data:image/jpeg;base64,'+base64.b64encode(b'\xff\xd8\xfftest\xff\xd9').decode()
        self.assertEqual(validate_profile({'name':'미나','avatar':image})['avatar'],image)
        self.assertIsNone(validate_profile({'name':'미나','avatar':None})['avatar'])
        for value in ['https://example.com/photo.jpg','data:image/svg+xml;base64,abc',image+'!',image+'a'*33000]:
            with self.subTest(value=value[:40]),self.assertRaises(InputError):
                validate_profile({'name':'미나','avatar':value})
