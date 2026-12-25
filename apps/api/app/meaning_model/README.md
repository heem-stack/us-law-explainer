The free model behind search by meaning (`app/services/meaning.py`).

- Source: `minishlab/potion-retrieval-32M` on Hugging Face, MIT licence, by
  The Minish Lab. SHA-256 of the original `model.safetensors`:
  `07609e5bd33aad37900b3fd62f4ec96f6daec88ca4d46b9d8b928bfababf6ea0`.
- It is a table: one row of 512 numbers for each of 63,091 word pieces. Each row
  is stored here as whole numbers from -127 to 127 (`vectors.npy`) and a factor
  (`scales.npy`), a quarter of the original size. On 10,507 sections the
  direction of the result differs from the original's by less than 0.0001 (cosine).
- `tokenizer.json` is unchanged.

It runs inside the API on the processor. Nothing is sent anywhere, and there is
no key and no fee.
