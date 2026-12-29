# How the 40 company boards were chosen

No board name is a guess. Every one comes from a link that somebody posted, and was then called to see if it works.

1. **Collect.** Links to Greenhouse, Lever and Ashby were taken from public internship lists on GitHub:
   [Bobwillrule](https://github.com/Bobwillrule/Canadian-Internship-List),
   [jenndryden](https://github.com/jenndryden/Canadian-Tech-Internships-and-New-Grad-2025),
   [mazentalsam](https://github.com/mazentalsam/Canada-CS-Internships-New-Grad),
   [negarprh](https://github.com/negarprh/Canadian-Tech-Internships-2027),
   [SimplifyJobs](https://github.com/SimplifyJobs/Summer2027-Internships),
   [vanshb03](https://github.com/vanshb03/Summer2027-Internships) and
   [zapplyjobs](https://github.com/zapplyjobs/Canada-Internships-2027).
   With Stripe and Faire, which were already known to work, that gave 115 boards.
2. **Call.** `backend/scripts/survey_boards.py` called each one. 13 no longer exist.
3. **Choose.**
   - 29 boards had a technical student job in Canada that day.
   - 11 had none, but the lists linked to them four times or more, and they still have other jobs in Canada.
   - Four boards with student jobs were left out, because the jobs are mostly not in tech: Elk Valley Resources
     (mining), Kensington Tours, The Brattle Group and GoMaterials.

## Measured on 29 December 2026

"Student job" means an internship or co-op, by title or by the type the company gave it.

| Company | Board | All postings | In Canada | Student jobs in Canada |
| --- | --- | ---: | ---: | ---: |
| Astera Labs | Greenhouse `asteraearlycareer2027` | 65 | 7 | 7 |
| Rivian and Volkswagen Group Technologies | Ashby `rivianvw.tech` | 162 | 22 | 6 |
| Tenstorrent | Greenhouse `tenstorrentuniversity` | 12 | 6 | 6 |
| Spaceium | Greenhouse `spaceium` | 11 | 11 | 5 |
| Stripe | Greenhouse `stripe` | 719 | 60 | 4 |
| Kepler Communications | Lever `kepler` | 26 | 25 | 4 |
| Waabi | Lever `waabi` | 69 | 43 | 3 |
| NPX | Ashby `NPX` | 26 | 26 | 3 |
| ShyftLabs | Lever `shyftlabs` | 23 | 17 | 3 |
| Acceldata | Lever `acceldata` | 40 | 11 | 3 |
| AON3D | Greenhouse `aon3d` | 5 | 5 | 3 |
| SiTime | Greenhouse `sitimecorporation` | 222 | 16 | 2 |
| Veeda AI | Ashby `veeda-ai` | 15 | 14 | 2 |
| Human Computer Lab | Ashby `human-computer-lab` | 4 | 4 | 2 |
| Georgian | Ashby `georgian` | 3 | 3 | 2 |
| Rocket Lab | Greenhouse `rocketlab` | 586 | 3 | 2 |
| DoorDash | Greenhouse `doordashcanada` | 34 | 34 | 1 |
| Float | Ashby `Float` | 20 | 20 | 1 |
| Cresta | Greenhouse `cresta` | 57 | 11 | 1 |
| TELUS Digital | Ashby `telus-digital` | 44 | 11 | 1 |
| Superhuman | Ashby `Superhuman Platform Inc` | 69 | 9 | 1 |
| Mirego | Lever `mirego` | 7 | 7 | 1 |
| Boson AI | Lever `bosonai` | 9 | 4 | 1 |
| Orennia | Greenhouse `orennia` | 10 | 4 | 1 |
| Yotta Labs | Ashby `yotta` | 4 | 3 | 1 |
| Horizon Trading Solutions | Greenhouse `horizontradingsolutions` | 18 | 2 | 1 |
| Wayve | Ashby `wayve` | 136 | 2 | 1 |
| Brave | Greenhouse `brave` | 5 | 1 | 1 |
| Steel | Ashby `steel` | 1 | 1 | 1 |
| EQ Bank | Lever `eqbank` | 56 | 56 | 0 |
| 1Password | Ashby `1password` | 62 | 40 | 0 |
| Moment Energy | Greenhouse `momentenergy` | 27 | 26 | 0 |
| Wealthsimple | Ashby `wealthsimple` | 27 | 26 | 0 |
| Solink | Ashby `solink` | 19 | 19 | 0 |
| Zip | Ashby `zip` | 109 | 18 | 0 |
| Robinhood | Greenhouse `robinhood` | 214 | 15 | 0 |
| Later | Greenhouse `later` | 26 | 11 | 0 |
| Magnet Forensics | Lever `magnetforensics` | 24 | 11 | 0 |
| NUVACORE | Lever `nuvacore` | 23 | 9 | 0 |
| Super.com | Ashby `super.com` | 10 | 8 | 0 |
| **Total** | 40 boards | **2,999** | **621** | **70** |

## Things to know

- **Late December is between hiring seasons.** The survey should be repeated in the new year.
- **Many large employers in Canada use other systems**, such as Workday, so this list adds to a normal job search and
  does not replace it.
- **Some boards last one season.** Astera Labs puts the year in the name (`asteraearlycareer2027`), so it will need a
  new name for 2028.

To change the list, edit `backend/src/coop/companies.json`.
