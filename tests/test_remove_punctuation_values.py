"""Exact outputs of BasePhonemizer.remove_punctuation, read from the loop that the one pattern replaced."""
import pytest

from scriptconv.phonemizers.base import BasePhonemizer

CASES = [
    ('Olá, mundo! Isto é um teste: 16:30 e 10,4.',
     'Olá mundo Isto é um teste 16:30 e 10,4'),
    ("don't stop-go ‐ well",
     "don't stop-go  well"),
    ('COVID-19 e Lisboa–Porto — fim',
     'COVID 19 e Lisboa Porto  fim'),
    ('Sim!Não? talvez... sim?!não',
     'Sim Não talvez sim não'),
    ('U.S.A.! go; e.g. end.Start',
     'USA go eg end Start'),
    ('said("yes")and either/or [x] …fim',
     'said yes and either or x fim'),
    ('да́!нет؟نعم؟لا',
     'да́ нет نعم لا'),
    ('…',
     ''),
    ('  ,.;  ',
     ''),
    ('a--b a—-b 1--2',
     'a b a b 1 2'),
    ('N,N-dimethyl yes,no 3.º',
     'N N-dimethyl yes no 3º'),
    ('»quote« and “q”„',
     'quote and q'),
    ('日本語、テスト。ok',
     '日本語テストok'),
    ('a_b $x +y 5%',
     'ab $x +y 5'),
    ('x\n.y\t!z',
     'x\ny\tz'),
    ('é.E x́!y',
     'é E x́ y'),
]


@pytest.mark.parametrize("text,expected", CASES)
def test_remove_punctuation_values(text, expected):
    assert BasePhonemizer.remove_punctuation(text) == expected
