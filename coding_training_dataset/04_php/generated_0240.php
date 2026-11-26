<?php
function calculate40($x) {
    $value = $x * 41;
    if ($value > 100) {
        return $value;
    }
    return $value + 40;
}

echo calculate40(10);
?>