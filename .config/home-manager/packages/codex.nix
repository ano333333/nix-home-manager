# nixpkgs の pkgs/by-name/co/codex/package.nix を参考にした codex のビルド。
# nixpkgs 側で別ファイルになっている librusty_v8.nix / fetchers.nix は
# このファイルに統合している。
#
# バージョン更新手順:
# 1. https://github.com/openai/codex/releases で最新の rust-vX.Y.Z を確認し version を更新
# 2. `nix flake prefetch --json github:openai/codex/rust-vX.Y.Z` で src の hash を更新
# 3. codex-rs/Cargo.lock の `v8` crate のバージョンを librustyV8Version に反映し、
#    下記 2 種の URL の各ターゲットの shas を更新（MODULE.bazel の
#    rusty_v8_<version>_* の sha256 を `nix hash convert --to sri` で変換してもよい）
#    https://github.com/openai/codex/releases/download/rusty-v8-v<version>/librusty_v8_ptrcomp_sandbox_release_<rustcTarget>.a.gz
#    https://github.com/openai/codex/releases/download/rusty-v8-v<version>/src_binding_ptrcomp_sandbox_release_<rustcTarget>.rs
# 4. cargoHash は lib.fakeHash に置き換えてビルドし、エラーに出る正しい値へ更新
#
# rustPlatform は呼び出し側から差し替えられるようにしている。nixpkgs 25.11 の
# rustc 1.91 では依存の sqlx 0.9 が要求する rustc 1.94 を満たせないため、
# home.nix からは nixpkgs-unstable の rustPlatform を渡している。
# aws-lc も同様に、aws-lc-sys が要求するバージョンを満たすよう unstable のものを渡す。
{ pkgs, rustPlatform ? pkgs.rustPlatform, aws-lc ? pkgs.aws-lc }:
let
  inherit (pkgs) lib stdenv;

  # nixpkgs の fetchers.nix / librusty_v8.nix / librusty_v8_src_binding.nix 相当。
  # codex-rs/Cargo.lock の v8 crate と同じバージョンを指定する。
  # v8 crate は openai-oss-forks のフォークで v8_enable_sandbox を有効にするため、
  # codex のリリースで配布されている ptrcomp_sandbox 版の成果物を使う。
  librustyV8Version = "152.2.0";
  librustyV8BaseUrl =
    "https://github.com/openai/codex/releases/download/rusty-v8-v${librustyV8Version}";

  # prebuilt の静的ライブラリ。
  librustyV8 = let
    shas = {
      x86_64-linux = "sha256-s7SQ8qqAntp/ascn+FH7AM6DVb5ygnV3z6rCjHE3280=";
      aarch64-linux = "sha256-EFRGSmIwBs314lriCHcAK/PtuaLC8+ZPRKhxR0KxXoc=";
      x86_64-darwin = "sha256-v+Gdm2M7YdmXgOzolpBCf+9LmFxrQZZTbq+UVxFm/CQ=";
      aarch64-darwin = "sha256-/qua4DhL66qZwdAAZURiydQhI9WHGFx4dqru99dv90k=";
    };
  in pkgs.fetchurl {
    name = "librusty_v8-${librustyV8Version}";
    url =
      "${librustyV8BaseUrl}/librusty_v8_ptrcomp_sandbox_release_${stdenv.hostPlatform.rust.rustcTarget}.a.gz";
    hash = shas.${stdenv.hostPlatform.system};
    meta = {
      version = librustyV8Version;
      sourceProvenance = with lib.sourceTypes; [ binaryNativeCode ];
    };
  };

  # 生成済みの bindgen バインディング。
  # v8 の build.rs はダウンロードを試みるため、RUSTY_V8_SRC_BINDING_PATH で
  # 事前取得したファイルを明示する。
  librustyV8SrcBinding = let
    shas = {
      x86_64-linux = "sha256-Pk1f7Nvg+YpgF+adfKglGad/sDLF615M2+zdPi7FGdU=";
      aarch64-linux = "sha256-Pk1f7Nvg+YpgF+adfKglGad/sDLF615M2+zdPi7FGdU=";
      x86_64-darwin = "sha256-udVlLrylFesr9MLuSmVRslZxF7Wqcg9DDSAyYW3X47U=";
      aarch64-darwin = "sha256-udVlLrylFesr9MLuSmVRslZxF7Wqcg9DDSAyYW3X47U=";
    };
  in pkgs.fetchurl {
    name = "src_binding-${librustyV8Version}";
    url =
      "${librustyV8BaseUrl}/src_binding_ptrcomp_sandbox_release_${stdenv.hostPlatform.rust.rustcTarget}.rs";
    hash = shas.${stdenv.hostPlatform.system};
    meta = {
      version = librustyV8Version;
      sourceProvenance = with lib.sourceTypes; [ binaryNativeCode ];
    };
  };

  installShellCompletions =
    stdenv.buildPlatform.canExecute stdenv.hostPlatform;
in rustPlatform.buildRustPackage (finalAttrs: {
  pname = "codex";
  version = "0.177.3";

  src = pkgs.fetchFromGitHub {
    owner = "openai";
    repo = "codex";
    tag = "rust-v${finalAttrs.version}";
    hash = "sha256-+F6+o65JDjYEDPFZ0GNbDdnQuarpK1mVULhpjVS+3P0=";
  };

  sourceRoot = "${finalAttrs.src.name}/codex-rs";

  cargoHash = "sha256-VhI0Y14sF+WoMW8TF6tJe1/Km1qcJ0P582tU1Z3zsqs=";

  __structuredAttrs = true;

  # upstream の release ビルドに合わせる。codex 本体に加え、V8 をプロセス外で
  # 実行するためのランタイム companion である codex-code-mode-host も含める。
  cargoBuildFlags = [ "--package" "codex-cli" "--package" "codex-code-mode-host" ];
  cargoCheckFlags = [ "--package" "codex-cli" "--package" "codex-code-mode-host" ];

  postPatch = ''
    substituteInPlace Cargo.toml \
      --replace-fail 'lto = "thin"' "" \
      --replace-fail 'codegen-units = 4' ""

    sed -i '1i#![recursion_limit = "256"]' chatgpt/src/lib.rs
  '';

  nativeBuildInputs = with pkgs; [
    clang
    cmake
    gitMinimal
    installShellFiles
    makeBinaryWrapper
    pkg-config
  ];

  buildInputs = with pkgs;
    [ aws-lc libclang oniguruma openssl sqlite zstd ] ++ lib.optionals stdenv.hostPlatform.isLinux [ libcap ];

  # bindgen が libclang を見つけられるよう LIBCLANG_PATH を設定する。
  # あわせて既知の誤検知（BoringSSL の a_bitstr.cc に対する GCC の
  # stringop-overflow）で警告がエラー扱いにならないよう調整している。
  env = {
    LIBCLANG_PATH = "${lib.getLib pkgs.libclang}/lib";
    NIX_CFLAGS_COMPILE = toString
      (lib.optionals stdenv.cc.isGNU [ "-Wno-error=stringop-overflow" ]
        ++ lib.optionals stdenv.cc.isClang [ "-Wno-error=character-conversion" ]);
    RUSTY_V8_ARCHIVE = librustyV8;
    RUSTY_V8_SRC_BINDING_PATH = librustyV8SrcBinding;
  } // lib.optionalAttrs stdenv.hostPlatform.isDarwin {
    # Darwin では lld でリンクする。nixpkgs の従来の ld64 はこのバイナリ向けの
    # ARM64 branch thunk を挿入できず `b(l) ARM64 branch out of range` になる。
    NIX_CFLAGS_LINK = "-fuse-ld=${lib.getExe' pkgs.lld "ld64.lld"}";
  };

  # テストの一部がネットワークやローカルシェル等へのアクセスを要求するため無効化。
  # upstream の更新が非常に速く、スキップ対象の追従コストに見合わないため。
  doCheck = false;

  postInstall = lib.optionalString installShellCompletions ''
    installShellCompletion --cmd codex \
      --bash <($out/bin/codex completion bash) \
      --fish <($out/bin/codex completion fish) \
      --zsh <($out/bin/codex completion zsh)
  '';

  postFixup = ''
    wrapProgram $out/bin/codex --prefix PATH : ${
      lib.makeBinPath ([ pkgs.ripgrep ]
        ++ lib.optionals stdenv.hostPlatform.isLinux [ pkgs.bubblewrap ])
    }
  '';

  doInstallCheck = true;
  nativeInstallCheckInputs = [ pkgs.versionCheckHook ];

  meta = {
    description = "Lightweight coding agent that runs in your terminal";
    homepage = "https://github.com/openai/codex";
    changelog =
      "https://raw.githubusercontent.com/openai/codex/refs/tags/rust-v${finalAttrs.version}/CHANGELOG.md";
    license = lib.licenses.asl20;
    mainProgram = "codex";
    platforms = lib.platforms.unix;
  };
})
