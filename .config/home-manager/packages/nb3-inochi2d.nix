# nb3-inochi2d skillのヘルパースクリプトをコマンドとして提供する
# - nb3: NanoGPT経由のNano Banana 3クライアント (標準ライブラリのみ、NANOGPT_API_KEYを使用)
# - i2d-layers: レイヤーPNGの検証・後処理・PSD化
# - i2d-rig: レイヤーマニフェストからinochi-cliのbatch JSONを生成
#
# スクリプト本体は skills/nb3-inochi2d/scripts/ にあり、skillからも直接参照できる。
{ pkgs }:
let
  scripts = ../skills/nb3-inochi2d/scripts;
  python = pkgs.python3.withPackages (ps: with ps; [ pillow numpy scipy psd-tools ]);
  mkCommand = name: script:
    pkgs.writeShellScriptBin name ''
      exec ${python}/bin/python3 -I ${scripts}/${script} "$@"
    '';
in pkgs.symlinkJoin {
  name = "nb3-inochi2d-tools";
  paths = [
    (mkCommand "nb3" "nb3.py")
    (mkCommand "i2d-layers" "layers.py")
    (mkCommand "i2d-rig" "rig.py")
  ];
}
