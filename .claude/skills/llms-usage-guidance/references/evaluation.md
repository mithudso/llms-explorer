# Evaluation notes

The formative evaluation used agent task replays, a source-file size census, and a qualitative review of retrieval traces. The full run records and local workflow proposals are private.

The results support starting with the smallest relevant navigation file and opening the authoritative source for verification. An instruction to read a context file did not establish that the agent did so. Check the recorded read or tool trace before attributing an answer to a file.

To repeat the comparison in another repository, freeze the task prompts and source revision, vary only the retrieval path, and record tool calls, bytes read, and correctness independently. Include cases where the requested file cannot answer the question. Report sample sizes before drawing conclusions about token use or retrieval quality.
