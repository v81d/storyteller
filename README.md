# Storyteller

Create practice reading passages from your Anki vocabulary.

<table>
    <tr>
        <td align="center">
            <img src="docs/screenshots/preview.png" alt="Vocabulary preview" width="400">
        </td>
        <td align="center">
            <img src="docs/screenshots/passage.png" alt="Personalized readings" width="400">
        </td>
        <td align="center">
            <img src="docs/screenshots/dictionary.png" alt="Pop-up dictionary" width="400">
        </td>
    </tr>
    <tr>
        <td align="center">
            <b>Vocabulary preview</b>
        </td>
        <td align="center">
            <b>Personalized readings</b>
        </td>
        <td align="center">
            <b>Pop-up dictionary</b>
        </td>
    </tr>
</table>

## Why?

Anki has been a lifesaver for memorizing vocabulary and studying languages efficiently.
But due to how minimal it is, it doesn't help you learn how to actually apply and understand what you memorize.
I tried looking for add-ons that can do exactly that (generate reading passages based on your vocabulary),
but I only managed to find one that was fully vibe-coded, buggy, and not user-friendly at all.

I created this add-on as a way to help me use the knowledge I learn from my Anki notes,
and I hope it helps you as much as it helps me. :)

## Features

- Multiple providers and models
- Create stories from any deck
- Multi-language support
- Adjust to your CEFR level
- Customize length, formality, style, and theme
- See a preview of your vocabulary (see screenshot)
- Pop-up dictionary with definitions from your own cards (see screenshot)

## Roadmap

- [ ] Custom provider/endpoint for generation
- [ ] Color-coded passage text
- [ ] Improve how the passage uses your words

## Acknowledgements

Thanks to these projects for making Storyteller possible:

- [Kilo](https://kilo.ai): Free anonymous model provider for the add-on.
- [AI Horde](https://aihorde.net): Free anonymous model provider run by volunteers.

## Installation

Storyteller is not packaged as an Anki add-on file yet, so you will need to copy it manually. Thankfully, Anki makes this very straightforward.

To install Storyteller as an Anki add-on manually, follow the instructions below:

1. Open Anki and navigate to **Tools > Add-ons** or press `Ctrl + Shift + A`.
2. Making sure no add-on is currently selected, press **View Files** to open the add-ons directory.
3. Open a terminal and `cd` to the add-ons directory.
4. Clone the repository:

```bash
git clone https://github.com/v81d/storyteller.git
```

5. Restart Anki and open **Tools > Storyteller** to check that the plugin was installed.

## Contributing

Please feel free to contribute by submitting a bug report, making a feature request, or submitting a pull request.

- Create an issue: https://github.com/v81d/storyteller/issues
- Submit a pull request: https://github.com/v81d/storyteller/issues

## License

Storyteller is free software distributed under the GNU General Public License, version 3.0 or later (GPL-3.0+).

You are free to use, modify, and share the software under the terms of the GPL. For full details, see the [GNU General Public License v3.0](https://www.gnu.org/licenses/gpl-3.0.html).
