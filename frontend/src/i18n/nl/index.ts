// One file per part of the app. Keys start with the name of the file, except in shell.
import shell from './shell'
import projects from './projects'
import editor from './editor'
import settings from './settings'
import onboarding from './onboarding'
import discover from './discover'
import rights from './rights'
import links from './links'
import publish from './publish'
import branding from './branding'
import customise from './customise'
import voice from './voice'
import create from './create'
import pictures from './pictures'
import voices from './voices'
import generate from './generate'
import errors from './errors'

const nl = {
  ...shell,
  ...projects,
  ...editor,
  ...settings,
  ...onboarding,
  ...discover,
  ...rights,
  ...links,
  ...publish,
  ...branding,
  ...customise,
  ...voice,
  ...create,
  ...pictures,
  ...voices,
  ...generate,
  ...errors,
}

export default nl
