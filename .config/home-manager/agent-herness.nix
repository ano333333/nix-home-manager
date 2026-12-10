# agent-herness（デスクトップ常駐の AI キャラクター）が呼ぶ Hermes Gateway。
# Gateway の設定は agent-herness の hermes/home-manager.nix にあり、ここでは使う LLM だけを決める。
# キーは ~/.config/agent-herness/hermes.env（API_SERVER_KEY）と llm.env（NANOGPT_API_KEY）に置く。
{ inputs, ... }: {
  imports = [ inputs.agent-herness.homeManagerModules.default ];

  # Gemini を NanoGPT 経由で使う。NanoGPT は OpenAI 互換の API なので、Hermes の custom endpoint にする。
  services.hermes-agent.settings.model = {
    provider = "custom";
    base_url = "https://nano-gpt.com/api/v1";
    key_env = "NANOGPT_API_KEY";
    default = "google/gemini-4-hydrogen";
    supports_vision = true;
  };
}
