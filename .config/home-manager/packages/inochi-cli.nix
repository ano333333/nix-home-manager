# Inochi2Dモデルをターミナルから閲覧・編集・レンダリングするCLI (https://github.com/w568w/inochi-cli)
#
# CMakeのFetchContentでInochi Creator / Inochi2D SDK / i2d-imgui / i18nを取得し、
# パッチを当ててからdubでビルドする構成になっている。
# Nixのサンドボックス内ではネットワークが使えないため、
# - FetchContentの取得元は事前に取得・パッチ済みのソースをFETCHCONTENT_SOURCE_DIR_*で渡す
# - dubの依存はbuildDubPackageがinochi-cli-dub-lock.jsonから用意する
#
# dub lockの再生成: ソースのルートで `nix run nixpkgs#dub-to-nix > inochi-cli-dub-lock.json`
{ pkgs }:
let
  inherit (pkgs) lib;
  version = "0-unstable-2026-10-15";

  src = pkgs.fetchFromGitHub {
    owner = "w568w";
    repo = "inochi-cli";
    rev = "90ee3f8da84fe99cf9a67d6955c91be1158e3058";
    hash = "sha256-OhaN07nv++NJM1Uj+Z+lgiCEcDcYTI10AjsPb0aEn9Y=";
  };

  # CMakeLists.txtのFetchContent_Declareと同じコミットに固定する
  creatorSrc = pkgs.fetchFromGitHub {
    owner = "Inochi2D";
    repo = "inochi-creator";
    rev = "371e5f4e21117102dbecc82371bfd9a6e2f5df02";
    hash = "sha256-9d3j5ZL6rGOjN1GUpCIfbjby0mNMvOK7BJbHYgwLY2k=";
  };
  sdkSrc = pkgs.fetchFromGitHub {
    owner = "Inochi2D";
    repo = "inochi2d";
    rev = "dda3a8f005f808104caa43183ab8753fb989e30f";
    hash = "sha256-wRc1kLhjFrqHKHDp/Bff/W9wm/qlpqIHdRlUmV+h16U=";
  };
  bindingsSrc = pkgs.fetchFromGitHub {
    owner = "Inochi2D";
    repo = "i2d-imgui";
    rev = "c6a78f4a7510fd31a86998b7ceedfc2916ecfae0";
    hash = "sha256-xzC+JSFGDZJqBTHuYD/fyjTjBMQyjeamfv8E21d7n3I=";
    fetchSubmodules = true;
  };
  i18nSrc = pkgs.fetchFromGitHub {
    owner = "KitsunebiGames";
    repo = "i18n";
    rev = "75c57ea0889d459b73765d932aec02f9b3e71b80";
    hash = "sha256-FozJdXfVCw7HImd5hXXqXypRKsFxq9L7LT8e0DMtCv8=";
  };

  # FetchContentのPATCH_COMMAND相当を事前に適用する
  patched = name: upstream: patch:
    pkgs.runCommand "inochi-cli-${name}-src" { nativeBuildInputs = [ pkgs.git ]; } ''
      cp -r --no-preserve=mode ${upstream} $out
      cd $out
      git apply ${patch}
    '';

  # CMakeのカスタムターゲットが呼ぶdubをオフラインで動かす
  dubOffline = pkgs.writeShellScript "dub" ''
    exec ${pkgs.dub}/bin/dub "$@" --skip-registry=all
  '';
in pkgs.buildDubPackage {
  pname = "inochi-cli";
  inherit version src;

  dubLock = ./inochi-cli-dub-lock.json;

  nativeBuildInputs = with pkgs; [ cmake git makeWrapper ];
  buildInputs = with pkgs; [ SDL2 freetype libGL libx11 dbus ];

  dontUseCmakeConfigure = true;

  # dubはpath依存のディレクトリにビルド成果物を書き込むため、書き込み可能な場所にコピーする
  buildPhase = ''
    runHook preBuild

    mkdir -p deps
    cp -r --no-preserve=mode ${patched "creator" creatorSrc "${src}/patches/creator.patch"} deps/creator
    cp -r --no-preserve=mode ${patched "sdk" sdkSrc "${src}/patches/sdk.patch"} deps/sdk
    cp -r --no-preserve=mode ${bindingsSrc} deps/bindings
    cp -r --no-preserve=mode ${patched "i18n" i18nSrc "${src}/patches/i18n.patch"} deps/i18n

    cmake -S . -B build \
      -DCMAKE_BUILD_TYPE=Release \
      -DBUILD_TESTING=OFF \
      -DCMAKE_INSTALL_PREFIX=$out \
      -DDUB=${dubOffline} \
      -DDC=${pkgs.ldc}/bin/ldc2 \
      -DFETCHCONTENT_FULLY_DISCONNECTED=ON \
      -DFETCHCONTENT_SOURCE_DIR_CREATOR=$PWD/deps/creator \
      -DFETCHCONTENT_SOURCE_DIR_SDK=$PWD/deps/sdk \
      -DFETCHCONTENT_SOURCE_DIR_BINDINGS=$PWD/deps/bindings \
      -DFETCHCONTENT_SOURCE_DIR_I18N=$PWD/deps/i18n
    cmake --build build --config Release --parallel $NIX_BUILD_CORES

    runHook postBuild
  '';

  installPhase = ''
    runHook preInstall
    cmake --install build --config Release
    runHook postInstall
  '';

  # 実行時にdlopenされるライブラリ (SDL2 / OpenGL) と、
  # ヘッドレスレンダリング用のXvfb / 動画・JPEG出力用のffmpegをPATHに含める
  postFixup = ''
    wrapProgram $out/bin/inochi \
      --prefix LD_LIBRARY_PATH : ${lib.makeLibraryPath (with pkgs; [ SDL2 libGL freetype ])} \
      --prefix PATH : ${lib.makeBinPath (with pkgs; [ xvfb-run xorg.xvfb xorg.xauth ffmpeg ])}
  '';

  meta = {
    description = "Inspect, edit and render Inochi2D models from the terminal";
    homepage = "https://github.com/w568w/inochi-cli";
    license = lib.licenses.bsd2;
    mainProgram = "inochi";
    platforms = lib.platforms.linux;
  };
}
