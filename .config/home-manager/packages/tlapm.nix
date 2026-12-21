# TLA+ Proof Manager (tlapm) と、同梱の TLA+ 言語サーバー tlapm_lsp。
# nixpkgs に無いため、upstream が配布しているビルド済みバイナリを使う。
#
# 注意: 1.6.0-pre はローリングのプレリリースで、同じ URL の成果物が
# 随時差し替えられる。hash が合わなくなったら以下で取り直す。
#   nix store prefetch-file https://github.com/tlaplus/tlapm/releases/download/1.6.0-pre/tlapm-1.6.0-pre-<target>.tar.gz
{ pkgs }:
let
  inherit (pkgs) lib stdenv;

  version = "1.6.0-pre";

  targets = {
    x86_64-linux = {
      target = "x86_64-linux-gnu";
      hash = "sha256-afSFCIXsm725nC4JR9lF0t78zAomrvLWbuc1ABiKN6c=";
    };
    aarch64-darwin = {
      target = "arm64-darwin";
      hash = "sha256-59BHARlYWrBzPl2nPPYs8TRM4kgRgbyLCiAb1V9WuJA=";
    };
  };

  t = targets.${stdenv.hostPlatform.system} or (throw
    "tlapm: unsupported system ${stdenv.hostPlatform.system}");
in stdenv.mkDerivation {
  pname = "tlapm";
  inherit version;

  src = pkgs.fetchurl {
    url =
      "https://github.com/tlaplus/tlapm/releases/download/${version}/tlapm-${version}-${t.target}.tar.gz";
    inherit (t) hash;
  };

  sourceRoot = "tlapm";

  nativeBuildInputs = lib.optionals stdenv.hostPlatform.isLinux
    [ pkgs.autoPatchelfHook ];
  buildInputs = lib.optionals stdenv.hostPlatform.isLinux [
    stdenv.cc.cc.lib # libstdc++, libgcc_s
    pkgs.zlib
    pkgs.gmp
  ];

  # バックエンド（Isabelle 等）が同梱物の相対パスを参照するため、
  # 展開したディレクトリ構成をそのまま $out に置く。
  installPhase = ''
    runHook preInstall
    mkdir -p $out
    cp -r . $out/
    runHook postInstall
  '';

  dontStrip = true;

  meta = {
    description = "TLA+ Proof Manager and TLA+ language server (tlapm_lsp)";
    homepage = "https://github.com/tlaplus/tlapm";
    license = lib.licenses.bsd2;
    mainProgram = "tlapm_lsp";
    platforms = builtins.attrNames targets;
    sourceProvenance = with lib.sourceTypes; [ binaryNativeCode ];
  };
}
