<?php
function calculate77($x) {
    $value = $x * 78;
    if ($value > 100) {
        return $value;
    }
    return $value + 77;
}

echo calculate77(10);
?>