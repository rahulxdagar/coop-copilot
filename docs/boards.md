# Where the jobs come from

97 company boards, and three lists that also know companies without such a board. No board name is a guess. Every one
comes from a link that somebody posted, and was then called to see if it works.

## The first 40, on 29 December 2026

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

## 50 more, on 31 December 2026

The first 40 came from the lists of that day. This time the question was who hires software and data students in Canada
in any season, so older lists, and a list from an earlier project, were read as well.

1. 132 more Greenhouse, Lever and Ashby boards were called. 7 no longer exist.
2. Two more job services were added, because both publish an address without a login and with full descriptions:
   Recruitee ([documentation](https://docs.recruitee.com/reference/intro-to-careers-site-api)) and Workable. 17 of their
   boards were called.
3. 50 boards were chosen: 15 have a software, data or AI job for students in Canada today, 32 had one before according
   to the lists and still hire in Canada, and 3 come from the earlier project's notes.
4. Left out: companies that copy jobs from others, second boards with the same jobs in French, companies that are not
   in tech, and boards that never had a student job on any of the lists.

Not possible: **SmartRecruiters** tells programs to stay away in its `robots.txt`. **Workday** and **BambooHR** have no
public address that they document. That leaves out most banks and telecom companies, so the lists below fill that gap.

## 7 more in Ottawa, on 1 January 2027

Fullscript, Lightspeed, Noibu, Spiria, SurveyMonkey, Syntronic and Versaterm hire in Ottawa and have a public board. None
of them had a student job on that day, so they are here for the next season.

## Three lists, on 31 December 2026

| List | What it has | How it is read |
| --- | --- | --- |
| [Freehire](https://freehire.me) | Student jobs from many career sites, with the full text | Its public API, every three hours, about 59 pages. Jobs that it has from LinkedIn and Indeed are left out |
| [SimplifyJobs](https://github.com/SimplifyJobs/Summer2027-Internships) | Title, company, city, season and degree | One file on GitHub, every hour |
| [vanshb03](https://github.com/vanshb03/Summer2027-Internships) | Title, company, city and season | One file on GitHub, every hour |

**Freehire is free only for your own job search**, or for a tool that you run for yourself. That is what this app is. Before
anybody else gets a login, Freehire has to come out, or needs a paid plan. The public demo has only made-up jobs, and
nothing from the lists.

**Freehire is asked four questions.** Two are about its own labels, "internship" and "intern". They miss jobs that are called
"Summer Student" and have no label, and jobs that Freehire calls not technical, such as a data student at a bank. Since 1
January 2027 two more questions look for "student", "intern" and "co-op" in the title. On that day they brought 107 more
software, data, AI or general student jobs in Canada, before doubles were merged. The app decides by itself what a job is
about, so the other jobs that these questions find are not shown.

**Energy companies come from Freehire**, because nearly all of them use Workday or something similar. It knows Shell,
Chevron, Suncor, Enbridge, Cenovus, Canadian Natural, TC Energy, Hydro Ottawa, Ontario Power Generation and many more. On 1
January 2027 they had 227 jobs in Canada with a student title, most of them in engineering, trades or business. The app
shows those about software, data or AI, and general student programs. Chevron had no student job in Canada on that day.

**Most jobs are in several places, and the app shows each one once.** The company's own board is the best copy, then
Freehire, then the lists on GitHub. Two copies are the same job if they have the same number in their link, or the same
company, title, length and city, or the same title, length, city and beginning of the text. A company can look for two
people with one title, so jobs on one company's own board are never merged that way.

**From GitHub, only the title is known.** Such a job always says "Only the title was read, so open the posting", and is
never "clear" or a strong fit. The season and the degrees come from the list. In a check of 79 jobs that were also there
with a full text, the degrees agreed in 76.

On that day the boards and lists had 2,930 open student jobs in Canada, and 839 different ones about software, data or AI:

| Best copy | Jobs |
| --- | ---: |
| Company board | 105 |
| Freehire, with the full text | 454 |
| GitHub, title only | 280 |

304 of the 839 were found in more than one place. Some doubles remain, when the company or the title is written in two
ways.

## The first 90 company boards, measured on 31 December 2026

"Student job" means an internship or co-op, by title or by the type the company gave it. Of the open ones, 105 are about
software, data or AI, and the app shows only those.

| Company | Board | All postings | In Canada | Student jobs in Canada |
| --- | --- | ---: | ---: | ---: |
| Huawei Canada | Recruitee `huaweicanada` | 186 | 186 | 51 |
| Lyft | Greenhouse `lyft` | 155 | 53 | 9 |
| Astera Labs | Greenhouse `asteraearlycareer2027` | 66 | 7 | 7 |
| Rivian and Volkswagen Group Technologies | Ashby `rivianvw.tech` | 162 | 22 | 6 |
| Tenstorrent | Greenhouse `tenstorrentuniversity` | 12 | 6 | 6 |
| Spaceium | Greenhouse `spaceium` | 11 | 11 | 5 |
| Stripe | Greenhouse `stripe` | 717 | 60 | 4 |
| Kepler Communications | Lever `kepler` | 26 | 25 | 4 |
| Waabi | Lever `waabi` | 69 | 43 | 3 |
| NPX | Ashby `NPX` | 26 | 26 | 3 |
| ShyftLabs | Lever `shyftlabs` | 23 | 17 | 3 |
| SiTime | Greenhouse `sitimecorporation` | 224 | 17 | 3 |
| DataVisor | Workable `datavisor-jobs` | 27 | 14 | 3 |
| Acceldata | Lever `acceldata` | 40 | 11 | 3 |
| AON3D | Greenhouse `aon3d` | 5 | 5 | 3 |
| Veeda AI | Ashby `veeda-ai` | 15 | 14 | 2 |
| Fours | Ashby `fours` | 6 | 4 | 2 |
| Human Computer Lab | Ashby `human-computer-lab` | 4 | 4 | 2 |
| Georgian | Ashby `georgian` | 3 | 3 | 2 |
| Rocket Lab | Greenhouse `rocketlab` | 576 | 3 | 2 |
| Connor, Clark & Lunn | Greenhouse `cclfg` | 74 | 55 | 1 |
| Squarepoint Capital | Greenhouse `squarepointcapital` | 84 | 52 | 1 |
| DoorDash | Greenhouse `doordashcanada` | 34 | 34 | 1 |
| Asana | Greenhouse `asana` | 117 | 28 | 1 |
| Epic Games | Greenhouse `epicgames` | 105 | 22 | 1 |
| Float | Ashby `Float` | 20 | 20 | 1 |
| Databricks | Greenhouse `databricks` | 684 | 18 | 1 |
| AlayaCare | Greenhouse `alayacare` | 23 | 17 | 1 |
| Cresta | Greenhouse `cresta` | 57 | 11 | 1 |
| Kensington Tours | Greenhouse `kensingtontours` | 21 | 11 | 1 |
| Pinterest | Greenhouse `pinterest` | 135 | 11 | 1 |
| Mistral AI | Ashby `mistral.ai` | 291 | 10 | 1 |
| Superhuman | Ashby `Superhuman Platform Inc` | 68 | 9 | 1 |
| Block | Greenhouse `block` | 173 | 8 | 1 |
| Mirego | Lever `mirego` | 7 | 7 | 1 |
| Boson AI | Lever `bosonai` | 9 | 4 | 1 |
| Orennia | Greenhouse `orennia` | 10 | 4 | 1 |
| Zaber Technologies | Workable `zaber` | 4 | 4 | 1 |
| Roblox | Greenhouse `roblox` | 251 | 3 | 1 |
| Yotta Labs | Ashby `yotta` | 4 | 3 | 1 |
| Horizon Trading Solutions | Greenhouse `horizontradingsolutions` | 18 | 2 | 1 |
| OpusClip | Ashby `opusclip` | 12 | 2 | 1 |
| Wayve | Ashby `wayve` | 136 | 2 | 1 |
| Brave | Greenhouse `brave` | 5 | 1 | 1 |
| Steel | Ashby `steel` | 1 | 1 | 1 |
| Cohere | Ashby `cohere` | 139 | 82 | 0 |
| Arc'teryx | Lever `arcteryx.com` | 155 | 76 | 0 |
| EQ Bank | Lever `eqbank` | 58 | 58 | 0 |
| Mercury | Greenhouse `mercury` | 54 | 43 | 0 |
| Xsolla | Lever `xsolla` | 176 | 42 | 0 |
| 1Password | Ashby `1password` | 65 | 41 | 0 |
| StackAdapt | Greenhouse `stackadapt` | 69 | 39 | 0 |
| Telesat | Lever `telesat` | 39 | 37 | 0 |
| Wealthsimple | Ashby `wealthsimple` | 28 | 27 | 0 |
| Moment Energy | Greenhouse `momentenergy` | 27 | 26 | 0 |
| Kabam | Lever `kabam` | 26 | 23 | 0 |
| Nasdaq | Greenhouse `nasdaq` | 137 | 20 | 0 |
| Remarcable | Ashby `remarcable-inc` | 37 | 19 | 0 |
| Solink | Ashby `solink` | 19 | 19 | 0 |
| Zip | Ashby `zip` | 111 | 19 | 0 |
| Robinhood | Greenhouse `robinhood` | 217 | 15 | 0 |
| Sardine | Ashby `sardine` | 34 | 15 | 0 |
| Achievers | Lever `achievers` | 18 | 14 | 0 |
| Bree | Ashby `bree` | 11 | 11 | 0 |
| Later | Greenhouse `later` | 26 | 11 | 0 |
| League | Greenhouse `leagueinc` | 12 | 11 | 0 |
| Magnet Forensics | Lever `magnetforensics` | 24 | 11 | 0 |
| TELUS Digital | Ashby `telus-digital` | 43 | 10 | 0 |
| Harvey | Ashby `harvey` | 324 | 9 | 0 |
| NUVACORE | Lever `nuvacore` | 23 | 9 | 0 |
| Toboggan Labs | Greenhouse `tobogganlabs` | 9 | 9 | 0 |
| Super.com | Ashby `super.com` | 10 | 8 | 0 |
| DRW | Greenhouse `drweng` | 137 | 7 | 0 |
| HeyGen | Greenhouse `heygen` | 21 | 7 | 0 |
| Tempo | Ashby `tempo-io` | 11 | 7 | 0 |
| General Magic | Ashby `generalmagic` | 6 | 6 | 0 |
| Terminal | Ashby `terminal` | 6 | 6 | 0 |
| AMI | Ashby `ami` | 10 | 5 | 0 |
| AltaML | Lever `altaml` | 6 | 4 | 0 |
| Hootsuite | Greenhouse `hootsuite` | 21 | 4 | 0 |
| Khan Academy | Greenhouse `khanacademy` | 5 | 4 | 0 |
| GeoComply | Lever `geocomply-2` | 9 | 3 | 0 |
| KRAFTON | Greenhouse `studiokraftonboard` | 3 | 3 | 0 |
| Pebl | Ashby `pebl` | 35 | 3 | 0 |
| Thinkific | Ashby `thinkific` | 3 | 3 | 0 |
| Diligent | Greenhouse `diligentcorporation` | 8 | 2 | 0 |
| INSTALILY AI | Greenhouse `instalilyai` | 21 | 2 | 0 |
| Exegy | Ashby `exegy` | 7 | 1 | 0 |
| Workstream | Greenhouse `workstream` | 26 | 1 | 0 |
| Geotab | Greenhouse `internshiplist2000` | 0 | 0 | 0 |
| **Total** | 90 boards | **6,922** | **1,642** | **148** |

## Things to know

- **Late December is between hiring seasons.** The survey should be repeated in the new year.
- **Huawei Canada has about half of the software jobs on the company boards.** It says "immediate opening" in
  nearly every posting, all year.
- **Many large employers in Canada use other systems**, such as Workday. The lists know many of their jobs, but not all, so
  this adds to a normal job search and does not replace it.
- **The two lists on GitHub are for one summer.** Their names have the year, so they need new names for 2028.
- **Some boards last one season.** Astera Labs puts the year in the name (`asteraearlycareer2027`), so it will need a
  new name for 2028.

To change the list, edit `backend/src/coop/companies.json`.
