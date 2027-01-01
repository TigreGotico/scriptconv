# F5-TTS `convert_char_to_pinyin`

- Project: F5-TTS
- URL: https://github.com/SWivid/F5-TTS
- Commit: `600e5fdfbf319f84735557aca80a7aaf60d487e6`
- Licence: MIT, in `LICENSE`

## Copied files

| File here | Path upstream |
|---|---|
| `pinyin_tokens.py` | `src/f5_tts/model/utils.py`, the function `convert_char_to_pinyin` |
| `LICENSE` | `LICENSE` |

## Local changes

`pinyin_tokens.py` is a port of one function. The other code of the upstream
file is not here.

- The function takes one `text: str` and returns one list of tokens. Upstream
  takes `text_list` and returns a list of lists.
- `is_chinese` and the translation table, `_CUSTOM_TRANS`, are at module level.
  Upstream defines both in the function, and names the table `custom_trans`.
- The function imports `rjieba` and `pypinyin`. Upstream imports them at the top
  of the module.
- The three cases for a segment are `if` blocks that end in `continue`.
  Upstream uses `if`, `elif` and `else`.
- In a mixed segment, an ASCII or Latin-1 character goes in with
  `tokens.append(char)`. Upstream uses `char_list.extend(c)`.
- The byte length of a segment is `len(segment.encode("utf-8"))`. Upstream uses
  `len(bytes(seg, "UTF-8"))`.
- The variables have other names, for example `tokens` for `char_list`.
- The range of `is_chinese` is in literal characters. Upstream writes `\u3100`
  and `\u9fff`.
- Type hints and docstrings are added, and the comments are different.

`LICENSE` is the upstream `LICENSE` after three lines of this project.

The header of `pinyin_tokens.py` calls the licence file `LICENSE.f5tts`, and
`LICENSE` calls the module `f5tts.py`. These two names mean `LICENSE` and
`pinyin_tokens.py`.
