series{ title="X6" start=2001.1 period=4 file="in.dat" format="free" }
x11{ mode=add seasonalma=msr sigmalim=(1.5 2.5)
  print=(b7 c7 d7 autosf)
  save=(b17 c17 d10 d11 d12 d13) }
