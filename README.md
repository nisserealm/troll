# troll

A coin is a user page. Minting pays into one pool. The page is a reader for that realm.

Realm path: `gno.land/r/g1hch7wujf2yq0jwauaucjn3xrzckf4t7ezha2hj/trollv2`

The page prints a `gnokey` command. It does not spend for you. On Onyx and mainnet the last word of that command is `YOURKEY`. Replace it with the name of the key in your gnokey keystore.

At the top of the page, next to skin, choose **Onyx** or **Mainnet**. The printed command and the numbers on the page follow that choice.

## Onyx

This path is not on Onyx until it is uploaded. After the package check passes, anyone can read it:

https://onyx.testnets.gno.land/r/g1hch7wujf2yq0jwauaucjn3xrzckf4t7ezha2hj/trollv2

From the repository root:

    python3 serve.py

Open http://127.0.0.1:8787/ and leave the net control on **Onyx**.

That reads `https://onyx.rpc.onbloc.xyz` and prints commands for chain id `onyx-1`. `serve.py` stays on this computer. It only reads the chain.

## Mainnet

This path is not on mainnet until it is uploaded. From `trollv2/`, with the key that owns the address above:

    gnokey maketx addpkg \
      -pkgpath "gno.land/r/g1hch7wujf2yq0jwauaucjn3xrzckf4t7ezha2hj/trollv2" \
      -pkgdir "." \
      -gas-fee 100000ugnot \
      -gas-wanted 80000000 \
      -simulate skip \
      -broadcast \
      -chainid gnoland-1 \
      -remote https://rpc.gno.land:443 \
      YOURKEY

The fee is 0.1 gnot. The chain also locks about 7 gnot for the stored source, and returns that lock if the data is deleted. A new package waits for the same package check as on Onyx before it runs.

Then read it at:

https://gno.land/r/g1hch7wujf2yq0jwauaucjn3xrzckf4t7ezha2hj/trollv2

Run `python3 serve.py`, open http://127.0.0.1:8787/, and set the net control to **Mainnet**. Commands then use chain id `gnoland-1` and `https://rpc.gno.land:443`.

