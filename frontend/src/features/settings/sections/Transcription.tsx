import { useQuery } from "@tanstack/react-query";
import { useMemo } from "react";

import { useModels } from "../../../api/models";
import { getSystem } from "../../../api/system";
import { Field, Select, Toggle } from "../../../components/ui";
import { useI18n } from "../../../i18n";
import { Group } from "../fields";
import { useSave } from "../save";
import { FaceModels, SpeechModels } from "../SpeechModels";

/** The larger languages the speech models know. */
const LANGUAGES = (
  "nl en de fr es it pt pl tr ar uk ru sv da no fi cs sk hu ro el bg hr sr he fa hi ur bn id ms " +
  "vi th ja ko zh"
).split(" ");

export function Transcription() {
  const { t, language } = useI18n();
  const { settings, save } = useSave();
  const { whisper } = settings;
  const system = useQuery({
    queryKey: ["system"],
    queryFn: getSystem,
    staleTime: Infinity,
  }).data;
  const languages = useMemo(() => {
    const names = new Intl.DisplayNames([language], { type: "language" });
    return LANGUAGES.map((code) => ({
      code,
      name: names.of(code) ?? code,
    })).sort((a, b) => a.name.localeCompare(b.name, language));
  }, [language]);

  return (
    <>
      <Group
        title={t("settings.model.label")}
        intro={t("settings.model.intro")}
      >
        <SpeechModels />
      </Group>
      <Group title={t("settings.speech.language")}>
        <Field
          label={t("settings.speech.language.label")}
          help={t("settings.speech.language.help")}
        >
          {(props) => (
            <Select
              {...props}
              className="max-w-72"
              value={whisper.language}
              onChange={(event) =>
                save({ whisper: { language: event.target.value } })
              }
            >
              <option value="">{t("settings.speech.language.auto")}</option>
              {languages.map(({ code, name }) => (
                <option key={code} value={code}>
                  {name}
                </option>
              ))}
            </Select>
          )}
        </Field>
      </Group>
      <Group title={t("settings.speech.speed")}>
        {system?.accel === "cuda" ? (
          <Toggle
            label={t("settings.speech.gpu")}
            help={t("settings.speech.gpu.help", {
              name: system.gpu_name ?? "NVIDIA",
            })}
            checked={whisper.use_gpu}
            onChange={(use_gpu) => save({ whisper: { use_gpu } })}
          />
        ) : system?.accel === "mps" ? (
          <AppleChip />
        ) : (
          <p className="text-sm text-muted">
            {t(system ? "settings.speech.cpu" : "settings.speech.checking")}
          </p>
        )}
      </Group>
      <Group
        title={t("settings.model.face")}
        intro={t("settings.model.face.intro")}
      >
        <FaceModels />
      </Group>
    </>
  );
}

/** The experimental use of a Mac's graphics chip, and what the trial said. */
function AppleChip() {
  const { t, language } = useI18n();
  const { settings, save } = useSave();
  const { whisper } = settings;
  const model = useModels().data?.find(({ id }) => id === whisper.model);
  const outcome = model?.chip?.outcome ?? "untried";
  const gain = (model?.chip?.gain ?? 1).toLocaleString(language, {
    maximumFractionDigits: 1,
  });
  return (
    <>
      <Toggle
        label={t("settings.speech.chip")}
        help={t("settings.speech.chip.help")}
        checked={whisper.use_apple_gpu}
        onChange={(use_apple_gpu) => save({ whisper: { use_apple_gpu } })}
      />
      {whisper.use_apple_gpu && model && (
        <p className="text-sm text-muted" role="status">
          {t(`settings.speech.chip.${outcome}`, { gain })}
        </p>
      )}
    </>
  );
}
