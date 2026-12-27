series{ title="X7" start=2001.4 period=12 file="in.dat" format="free" }
transform{ function=log }
arima{ model=(0 1 1)(0 1 1) }
forecast{ maxlead=12 save=fct }
x11{ mode=mult seasonalma=msr trendma=13 sigmalim=(1.5 2.5)
  print=(b7 c7 d7 autosf)
  save=(b17 c17 d10 d11 d12 d13) }
