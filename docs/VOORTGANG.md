# Voortgang

Bijgewerkt bij elke fase. Het bouwplan staat in [SPECIFICATION.md, hoofdstuk 14](../SPECIFICATION.md#14-bouwplan).

| Fase | Status | Branch |
|---|---|---|
| 0. Basis | Klaar voor review | `claude/fase-0-basis` |
| 1. Installeerbare app | Nog te doen | |
| 2. Clips uit eigen bestanden | Nog te doen | |
| 3. Ontdekken | Nog te doen | |
| 4. Van trend naar clip | Nog te doen | |
| 5. Publiceren | Nog te doen | |
| 6. Aanpassen | Nog te doen | |
| 7. Release 1.0 | Nog te doen | |

## Fase 0: basis

**Af**

- Mapindeling volgens hoofdstuk 5.4
- Verwerkingscode uit `artbyjazi/autoclip`, vastgezet op commit `5d0eac3`, met tests en herkomst in `THIRD_PARTY_NOTICES.md`
- Lint, typecontrole en tests voor Python en TypeScript
- CI met controle op kwetsbaarheden en gelekte sleutels
- Licentie MIT, zoals voorgesteld in de README

**Bewust niet overgenomen**

- Download met browsercookies (hoofdstuk 7.2 verbiedt dit)
- Sleutels als leesbare tekst bewaren als de sleutelhanger ontbreekt (hoofdstuk 12.3)
- Opdrachtregelprogramma, Docker en sprekerherkenning met WhisperX. Die laatste vraagt PyTorch en een los account.

## Wat de eigenaar moet doen

- [ ] Pull requests in volgorde beoordelen en samenvoegen, te beginnen met fase 0
