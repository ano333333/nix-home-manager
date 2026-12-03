# skills を ~/.claude/skills と ~/.agents/skills に配置する。
# codex はファイル単位のシンボリックリンクだと skill を読み込めないため、skill ごとのディレクトリをシンボリックリンクにする。
{ lib, ... }:
let
  skillNames = builtins.attrNames
    (lib.filterAttrs (_: type: type == "directory") (builtins.readDir ./skills));
  skillFiles = dir:
    lib.listToAttrs (map (name: {
      name = "${dir}/${name}";
      value.source = ./skills + "/${name}";
    }) skillNames);
in {
  home.file = skillFiles ".claude/skills" // skillFiles ".agents/skills";
}
