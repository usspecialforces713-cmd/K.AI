<?php
function calculate52($x) {
    $value = $x * 53;
    if ($value > 100) {
        return $value;
    }
    return $value + 52;
}

echo calculate52(10);
?>